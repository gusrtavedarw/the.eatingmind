#!/usr/bin/env python3
"""먹는마음 2편 97샷의 HyperFrames 프로젝트를 만든다.

저장소 루트에서 실행:
  .venv/bin/python -I production/night-hunger/export/main/build.py
  .venv/bin/python -I production/night-hunger/export/main/build.py --range S001-S030 --render
  .venv/bin/python -I production/night-hunger/export/main/build.py --render

구간 시험본은 export/test/에 두고 전체 조립은 export/main/에 둔다.
전체 MP4는 export/night_full.mp4에 쓴다.
수프·팝콘 편 build.py의 자막, 음량 정규화, HyperFrames 서브컴포지션 방식을 사용한다.
"""
import argparse
from functools import lru_cache
import html
import json
import math
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.signal import lfilter
import soundfile as sf


HERE = Path(__file__).resolve().parent
EP = HERE.parents[1]
REPO = EP.parents[1]
GEN = EP / "shotlist/gen"
REC = EP / "recording/out"
VOICE = REC / "elevenlabs/shots"
INTRO = REPO / "production/brand/intro/make_intro.py"
FONTS = Path.home() / "Library/Fonts"
FONT_NAMES = ("Pretendard-Medium.otf", "Paperlogy-8ExtraBold.ttf", "Paperlogy-5Medium.ttf")
ICON_NAMES = ("sun", "meal", "bed", "moon")
WIDTH, HEIGHT, FPS, SR = 1920, 1080, 30, 48000
SAMPLES_PER_FRAME = SR // FPS
INK, VERM, CREAM = "#262321", "#B84530", "#F3EBDD"
INTRO_SHOTS = ("S009", "S010")
VIDEOS = {"S007": "S007_t2.mp4", "S061": "S061_t1.mp4", "S082": "S082_t3.mp4"}
MG = {
    *(f"S{i:03}" for i in range(19, 31)),
    "S038", "S039", "S040", "S041", "S046", "S047", "S084", "S090",
}
DISSOLVE = 0.4
FADE_END = 0.8
LEAD = 1.0
SECTION_GAP = 1.0
MASTER_I, MASTER_TP = -14.0, -1.0

# 긴 쉼은 녹음의 쉼이 이미 이보다 길면 그대로 둔다. S095는 합의한 1.5초로 고정한다.
PAUSE_MIN = {"S008": 0.35, "S035": 0.35, "S073": 0.75, "S092": 0.75}


def command(*args, **kwargs):
    return subprocess.run([str(arg) for arg in args], check=True, **kwargs)


def as_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, content):
    path.write_text(content, encoding="utf-8")


def intro_sound_dir(config, explicit):
    candidates = [INTRO.parent / "assets/sound_raw"]
    if explicit:
        candidates = [explicit]
    elif not all((candidates[0] / f"{name}.mp3").is_file() for name in config["sound"].values()):
        worktrees = command("git", "-C", REPO, "worktree", "list", "--porcelain", text=True, capture_output=True)
        candidates.extend(Path(line[9:]) / "production/brand/intro/assets/sound_raw"
                          for line in worktrees.stdout.splitlines() if line.startswith("worktree "))
    for candidate in candidates:
        if all((candidate / f"{name}.mp3").is_file() for name in config["sound"].values()):
            return candidate.resolve()
    raise SystemExit("공용 인사 음원 5개를 찾을 수 없습니다. --intro-sounds에 sound_raw 폴더를 지정하세요.")


# 공용 인사의 밝은 종이용 오려내기에 맞춰 과슈 그림의 오브제 외곽을 흰 바탕에 얹는다.
# 각 점은 그림 원본의 가로·세로 비율이다. 빈 접시와 낮은 등처럼 둥근 물건은 타원도 쓴다.
INTRO_MASKS = {
    "S060": [("ellipse", (.144, .094, .673, .631))],
    "S013": [("polygon", [(.622,.30),(.65,.279),(.81,.274),(.838,.303),(.82,.401),
                         (.787,.48),(.746,.51),(.697,.50),(.657,.45),(.63,.36)])],
    "S003": [("polygon", [(.169,.73),(.234,.275),(.297,.252),(.343,.282),(.479,.198),
                         (.514,.528),(.568,.713),(.41,.707)])],
    "S006": [("ellipse", (.484,.493,.567,.651)), ("ellipse", (.597,.438,.648,.652)),
             ("polygon", [(.436,.41),(.463,.407),(.527,.57),(.507,.581),(.48,.549)]),
             ("polygon", [(.57,.40),(.595,.404),(.573,.543),(.54,.565),(.535,.545)])],
    "S016": [("polygon", [(.305,.243),(.331,.113),(.406,.106),(.428,.241),(.382,.255),
                         (.377,.284),(.397,.308),(.4,.362),(.382,.385),(.339,.374),
                         (.331,.32),(.346,.279),(.349,.246)])],
    "S033": [("polygon", [(.212,.169),(.355,.106),(.373,.13),(.442,.438),(.431,.478),
                         (.299,.522),(.272,.499),(.215,.199)])],
    "S059": [("ellipse", (.204,.125,.674,.626)),
             ("polygon", [(.212,.327),(.653,.337),(.633,.567),(.55,.627),(.363,.624),(.238,.51)])],
    "S081": [("ellipse", (.313,.132,.485,.435)), ("ellipse", (.487,.137,.645,.429)),
             ("ellipse", (.131,.431,.289,.714)), ("ellipse", (.536,.428,.700,.715)),
             ("ellipse", (.698,.429,.857,.706)),
             ("polygon", [(.289,.482),(.537,.482),(.537,.681),(.289,.681)]),
             ("polygon", [(.150,.426),(.298,.095),(.335,.136),(.306,.208),(.279,.261),
                          (.283,.331),(.259,.407),(.221,.430),(.202,.410),(.159,.446)])],
    "S063": [("ellipse", (.38,.118,.588,.553)),
             ("ellipse", (.58,.16,.666,.499)),
             ("polygon", [(.305,.615),(.331,.382),(.379,.197),(.428,.137),(.434,.169),(.402,.236),
                          (.368,.415),(.392,.482),(.47,.466),(.468,.5),(.416,.555),(.359,.647)])],
}


def intro_cutout(prep, src, hint, target):
    shapes = INTRO_MASKS.get(src.stem)
    if not shapes:
        return prep(src, hint, target)
    with Image.open(src) as source:
        image = source.convert("RGB")
    mask = Image.new("L", image.size)
    draw = ImageDraw.Draw(mask)
    for kind, points in shapes:
        if kind == "ellipse":
            a, b, c, d = points
            draw.ellipse((a * image.width, b * image.height, c * image.width, d * image.height), fill=255)
        else:
            draw.polygon([(x * image.width, y * image.height) for x, y in points], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(3.5))
    stage = target.with_name(f"source-{target.name}")
    Image.composite(image, Image.new("RGB", image.size, "#FFFFFF"), mask).save(stage)
    try:
        prepared = prep(stage, hint, target)
        if src.stem == "S060":
            # 접시를 잡은 손가락보다 접시 가운데로 점이 떨어지게 한다.
            prepared["ax"], prepared["ay"] = prepared["w"] / 2, prepared["h"] / 2
        return prepared
    finally:
        stage.unlink()


def shared_intro(out, config, explicit):
    # 공용 스크립트는 읽어 실행하고, 이 워크트리에 음원이 없으면 원본 워크트리 경로를 건넨다.
    entry = runpy.run_path(str(INTRO))["main"]
    entry.__globals__["SOUND_RAW"] = intro_sound_dir(config, explicit)
    prep = entry.__globals__["prep"]
    entry.__globals__["prep"] = lambda src, hint, target: intro_cutout(prep, src, hint, target)
    argv = sys.argv
    try:
        sys.argv = [str(INTRO), str(EP / "intro.json"), "--out", str(out)]
        entry()
    finally:
        sys.argv = argv
    return as_json(out / "assets/intro/intro.json")


def source_shots():
    data = as_json(EP / "storyboard/review/shots.json")
    rows = {}
    for line in (EP / "shotlist/샷리스트.md").read_text(encoding="utf-8").splitlines():
        if re.match(r"\| S\d{3} \|", line):
            sid, _, _, script, _, _, layout, _, motion, sound, label = (c.strip() for c in line.strip("|").split("|"))
            rows[sid] = dict(script=script, layout=layout, motion=motion, sound=sound, label=label)
    shots = [dict(shot, **rows[shot["id"]])
             for section in data["sections"] for scene in section["scenes"] for shot in scene["shots"]]
    voice = as_json(VOICE / "shots.json")
    if [shot["id"] for shot in shots] != list(voice) or len(shots) != data["shots"]:
        raise ValueError("콘티·샷 리스트·녹음 샷 순서가 일치하지 않습니다.")
    if set(data["mg_ids"]) != MG or sum(s["label"] != "—" for s in shots) != 34:
        raise ValueError("도식 또는 화면 글자 샷 수가 달라졌습니다.")
    return shots, voice


def timetable(shots, voice, intro):
    timing, scenes = {}, {}
    clock = 0.0
    for index, shot in enumerate(shots):
        sid = shot["id"]
        read = voice[sid]
        following = voice[shots[index + 1]["id"]] if index + 1 < len(shots) else None
        same_section = following and following["section"] == read["section"]
        pause = (following["pause_before"] or 0) if same_section else (SECTION_GAP if following else 0)
        pause = 1.5 if sid == "S095" else max(pause, PAUSE_MIN.get(sid, 0))
        lead = LEAD if index == 0 else 0.0
        voice_offset = lead
        length = lead + read["dur"] + pause
        if sid == "S009":
            length = intro["voice"]["line2"]
            voice_offset = intro["voice"]["line1"]
        elif sid == "S010":
            length = intro["duration"] - intro["voice"]["line2"]
            voice_offset = 0
        elif sid == "S011":
            # 공용 인사 8초 다음의 02→03 쉼은 실험 첫 그림에 둔다.
            length += SECTION_GAP
            voice_offset += SECTION_GAP
        elif sid == "S097":
            length += FADE_END

        first, stop = round(clock * FPS), round((clock + length) * FPS)
        timing[sid] = dict(start=first / FPS, end=stop / FPS, dur=(stop - first) / FPS,
                           vstart=clock + voice_offset, vdur=read["dur"], section=read["section"])
        scenes.setdefault(shot["scene"], [first / FPS, stop / FPS])[1] = stop / FPS
        clock += length
    return timing, scenes


def fresh(path, source):
    return not path.exists() or path.stat().st_mtime < source.stat().st_mtime


def drying_patch(source, target):
    """배 주변 물자국을 덮을 인접 상판의 붓결을 준비한다."""
    with Image.open(source) as image:
        base = image.convert("RGB")
    mask = Image.new("L", base.size)
    draw = ImageDraw.Draw(mask)
    for ellipse in ((989, 750, 1106, 768), (1093, 770, 1192, 797), (1192, 797, 1272, 816)):
        draw.ellipse(ellipse, fill=255)
    moved = base.crop((981, 811, 1282, 897))
    moved.putalpha(mask.filter(ImageFilter.GaussianBlur(5)).crop((981, 741, 1282, 827)))
    moved.save(target)


def prepare_pictures(out, shots, timing):
    for folder in ("img", "video", "fonts", "audio"):
        (out / "assets" / folder).mkdir(parents=True, exist_ok=True)
    for name in FONT_NAMES:
        target = out / "assets/fonts" / name
        if fresh(target, FONTS / name):
            shutil.copy2(FONTS / name, target)
    selected = {shot["id"] for shot in shots}
    if selected & MG:
        icon_dir = out / "assets/icons"
        icon_dir.mkdir(exist_ok=True)
        for kind in ICON_NAMES:
            source = HERE / "icons" / f"{kind}.png"
            target = icon_dir / source.name
            if fresh(target, source):
                shutil.copy2(source, target)
    ids = selected - MG - set(INTRO_SHOTS) - VIDEOS.keys()
    if "S090" in selected:
        ids.add("S089")
    for sid in sorted(ids):
        src, dst = GEN / f"{sid}.png", out / "assets/img" / f"{sid}.jpg"
        if fresh(dst, src):
            with Image.open(src) as image:
                image.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS).save(dst, quality=95, subsampling=0)
        if sid == "S062":
            drying_patch(dst, dst.with_name("S062-patch.png"))
    for sid in (shot["id"] for shot in shots if shot["id"] in VIDEOS):
        src = REC / "video" / VIDEOS[sid]
        dst = out / "assets/video" / f"{sid}.mp4"
        duration = timing[sid]["dur"]
        command("ffmpeg", "-v", "error", "-y", "-i", src, "-an", "-vf",
                f"fps={FPS},scale={WIDTH}:{HEIGHT}:flags=lanczos,tpad=stop_mode=clone:stop_duration={duration:.6f}",
                "-frames:v", round(duration * FPS), "-c:v", "libx264", "-crf", 16,
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst)


# 자막과 강조 글자의 시각은 샷 음성의 말소리 범위와 에너지 골을 함께 쓴다.
@lru_cache
def speech_runs(path):
    samples, rate = sf.read(path, dtype="float32")
    hop = rate // 100
    blocks = samples[:len(samples) // hop * hop].reshape(-1, hop)
    on = np.sqrt(np.mean(blocks ** 2, axis=1)) > 10 ** (-45 / 20)
    runs, index = [], 0
    while index < len(on):
        if not on[index]:
            index += 1
            continue
        end = index + 1
        while end < len(on) and on[end:end + 25].any():
            end += 1
        runs.append((index / 100, end / 100))
        index = end
    return runs or [(0, len(samples) / rate)]


def speech_weight(text):
    # 화면의 숫자는 낭독할 때 여러 음절을 차지한다(예: 2013년, 24시간).
    spoken = text.translate(str.maketrans({"0": "영", "1": "일", "2": "이", "3": "삼", "4": "사",
                                          "5": "오", "6": "육", "7": "칠", "8": "팔", "9": "구"}))
    return len(re.findall(r"[가-힣]", spoken))


def chunks(text):
    out = []
    for sentence in re.split(r"(?<=[.?!])\s+", text):
        merged = []
        for part in re.split(r"(?<=,)\s+", sentence.strip()):
            if not part:
                continue
            if merged and min(speech_weight(merged[-1]), speech_weight(part)) < 9:
                merged[-1] += " " + part
            else:
                merged.append(part)
        out.extend(re.sub(r"[.,]$", "", part) for part in merged)
    return out


def captions_for(shots, timing, voice):
    captions = []
    for shot in shots:
        sid = shot["id"]
        if sid in INTRO_SHOTS:
            continue
        t = timing[sid]
        runs = speech_runs(VOICE / f"{sid}.wav")
        parts = chunks(voice[sid]["text"])
        weights = np.cumsum([0] + [max(1, speech_weight(p)) for p in parts])
        first, last = runs[0][0], runs[-1][1]
        bounds = first + (last - first) * weights / weights[-1]
        gaps = [(a[1], b[0]) for a, b in zip(runs, runs[1:])]
        pairs = [(b, b) for b in bounds]
        for index, boundary in enumerate(bounds[1:-1], 1):
            close = min(gaps, key=lambda gap: abs(sum(gap) / 2 - boundary), default=None)
            if close and abs(sum(close) / 2 - boundary) < 0.45 and bounds[index - 1] + 0.25 < close[0] < close[1] < bounds[index + 1] - 0.25:
                pairs[index] = close
        for index, part in enumerate(parts):
            a = max(t["start"], t["vstart"] + pairs[index][1] - 0.06)
            b = min(t["end"], t["vstart"] + pairs[index + 1][0] + 0.15)
            if captions and captions[-1]["end"] > a:
                captions[-1]["end"] = a
            captions.append(dict(shot=sid, text=part, start=a, end=b))
    return captions


# 4단계에서 고른 벌의 받아쓰기에서 가져온 샷 안 낱말 시각. 컷보다 앞에 놓인 낱말은 0초로 둔다.
READ_CUES = {
    ("S011", "2013년"): 0.00,
    ("S019", "24시간"): 1.04,
    ("S020", "20시간"): 0.00,
    ("S023", "4시간"): 0.40,
    ("S025", "공복"): 0.29,
    ("S026", "위 줄은"): 2.92,
    ("S027", "아래 줄은"): 0.00,
    ("S028", "똑같이"): 0.55,
    ("S028", "아침에"): 4.71,
    ("S029", "저녁에"): 1.09,
    ("S033", "11명"): 1.66,
    ("S036", "체온"): 1.36,
    ("S037", "몸이"): 1.15,
    ("S039", "평균"): 0.00,
    ("S039", "아침 8시"): 2.20,
    ("S040", "저녁 8시"): 1.18,
    ("S042", "열량"): 1.26,
    ("S043", "뚜렷하게"): 0.00,
    ("S046", "11명"): 1.68,
    ("S046", "호르몬"): 4.58,
    ("S065", "허전하다는"): 1.24,
    ("S066", "보이고"): .84,
    ("S067", "두 날"): 0.00,
    ("S068", "오래 굶은"): 0.00,
    ("S068", "막 먹은"): 2.82,
    ("S076", "아침에는"): .66,
    ("S077", "밤에는"): 0.00,
    ("S080", "몇 시에"): .96,
    ("S084", "배고픔"): 0.65,
    ("S084", "그만큼"): 1.97,
    ("S087", "내 의지만"): 0.00,
    ("S090", "먹고"): 0.97,
    ("S090", "몸이"): 2.85,
    ("S092", "지금"): 0.00,
}


def word_time(sid, word, timing, voice, captions):
    t = timing[sid]
    if (sid, word) in READ_CUES:
        return t["vstart"] + READ_CUES[sid, word]
    for caption in captions:
        if caption["shot"] == sid and word in caption["text"]:
            prefix = caption["text"].split(word, 1)[0]
            fraction = speech_weight(prefix) / max(1, speech_weight(caption["text"]))
            begin = max(t["vstart"], caption["start"] + 0.06)
            end = min(caption["end"], t["vstart"] + t["vdur"])
            return begin + (end - begin) * fraction
    # 샷 리스트의 요약 문구와 실제 호흡이 다를 때도 해당 구절의 위치를 찾는다.
    script = voice[sid]["text"]
    if word not in script:
        raise ValueError(f"{sid}: 녹음 대사에 '{word}' 없음")
    fraction = speech_weight(script.split(word, 1)[0]) / speech_weight(script)
    return t["vstart"] + t["vdur"] * fraction


# 소리 섞기. BS.1770 통합 음량과 모멘터리 최대치는 1편에서 쓴 기준을 따른다.
def blocks(samples):
    pre = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285],
                  [1, -1.69065929318241, 0.73248077421585], samples, axis=0)
    weighted = lfilter([1, -2, 1], [1, -1.99004745483398, 0.99007225036621], pre, axis=0)
    sums = np.concatenate(([0.0], np.cumsum(np.square(weighted).sum(axis=1))))
    width, hop = int(0.4 * SR), int(0.1 * SR)
    if len(samples) < width:
        return np.array([sums[-1] / max(1, len(samples))])
    index = np.arange(0, len(samples) - width + 1, hop)
    return (sums[index + width] - sums[index]) / width


def lufs(samples):
    power = blocks(samples)
    power = power[-0.691 + 10 * np.log10(power + 1e-15) > -70]
    if not len(power):
        return -70
    gated = power[power > power.mean() / 10]
    return -0.691 + 10 * np.log10(gated.mean())


def load_audio(path):
    if path.suffix == ".wav":
        samples, rate = sf.read(path, dtype="float32", always_2d=True)
        if rate == SR:
            return np.repeat(samples, 2, axis=1) if samples.shape[1] == 1 else samples[:, :2]
    raw = command("ffmpeg", "-v", "error", "-i", path, "-ar", SR, "-ac", 2,
                  "-f", "f32le", "-", capture_output=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2)


def tile(samples, count):
    if len(samples) >= count:
        return samples[:count]
    cross = min(SR // 20, len(samples) // 4)
    step = len(samples) - cross
    out = np.empty((count, 2), np.float32)
    out[:len(samples)] = samples
    fade = np.linspace(0, 1, cross, dtype=np.float32)[:, None]
    for pos in range(step, count - cross, step):
        end = min(count - pos, len(samples))
        out[pos:pos + cross] = out[pos:pos + cross] * (1 - fade) + samples[:cross] * fade
        out[pos + cross:pos + end] = samples[cross:end]
    return out


def measure(path):
    log = command("ffmpeg", "-hide_banner", "-i", path, "-af", "loudnorm=print_format=json",
                  "-f", "null", "-", capture_output=True, text=True).stderr
    info = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', log)[0])
    return float(info["input_i"]), float(info["input_tp"])


def mix(out, timing, scenes, selected, intro_config, start, stop, cue):
    n0 = round(start * SR)
    n = round(stop * SR) - n0
    master = np.zeros((n, 2), np.float32)

    def put(samples, at, gain=1, fade_in=0, fade_out=0):
        offset = round(at * SR) - n0
        lo, hi = max(0, -offset), min(len(samples), n - offset)
        if hi <= lo:
            return
        envelope = np.full(hi - lo, gain, np.float32)
        if fade_in:
            envelope *= np.minimum(1, np.arange(lo, hi) / (fade_in * SR))
        if fade_out:
            envelope *= np.minimum(1, np.arange(len(samples) - lo - 1, len(samples) - hi - 1, -1) / (fade_out * SR))
        master[offset + lo:offset + hi] += samples[lo:hi] * envelope[:, None]

    for sid in selected:
        source = VOICE / f"{sid}.wav"
        if sid in INTRO_SHOTS:
            key = "line1" if sid == "S009" else "line2"
            source = EP / intro_config["voice"][key]
        put(load_audio(source), timing[sid]["vstart"])
    voice_level = lufs(master)

    def bed(path, a, b, relative, fade_in, fade_out, repeat=False):
        if a >= stop or b <= start:
            return
        samples = load_audio(path)
        count = round((b - a) * SR)
        if repeat:
            samples = tile(samples, count)
        else:
            samples = samples[:count]
        put(samples, a, 10 ** ((voice_level + relative - lufs(samples)) / 20), fade_in, fade_out)

    for filename, first, last in (
        ("A_experiment_t2.mp3", "C07", "C21"),
        ("B_everyday_t1.mp3", "C22", "C34"),
        ("C_revisit_t2.mp3", "C35", "C48"),
        ("D_motif_t2.mp3", "C49", "C49"),
    ):
        bed(REC / "music" / filename, scenes[first][0], scenes[last][1], -16, 0.9, 1.45)
    a = scenes["C07"][0]
    bed(REC / "music/D_motif_t2.mp3", a, a + 2.8, -16, 0.07, 0.8)
    if start < scenes["C06"][1] and stop > scenes["C06"][0]:
        put(load_audio(out / "assets/intro/intro_fx.wav"), scenes["C06"][0])

    def sfx(number):
        take = 1 if number in (11, 12, 14) else 2
        return next((REC / "sfx").glob(f"sfx{number:02}_*_t{take}.mp3"))

    def span(first, last):
        if first.startswith("C"):
            return scenes[first][0], scenes[last][1]
        return timing[first]["start"], timing[last]["end"]

    for number, spans in (
        (1, [("C01", "C01"), ("S004", "S004"), ("S007", "S008"), ("S014", "S014"), ("C35", "C35"), ("S089", "S090")]),
        (5, [("C09", "C09"), ("C16", "C17"), ("S088", "S088")]),
        (7, [("C21", "C21"), ("C24", "C24"), ("C38", "C39"), ("C43", "C43"), ("S091", "S092"), ("C47", "C48")]),
        (9, [("S053", "S053")]),
        (12, [("C26", "C29")]),
    ):
        for first, last in spans:
            a, b = span(first, last)
            bed(sfx(number), a, b, -24, 0.20, 0.45, repeat=True)

    for number, sid, word, delay, limit in (
        (2, "S003", "바스락", 0, None),
        (3, "S005", "", 0.08, None),
        (4, "S006", "", 0.16, None),
        (6, "S032", "표시", -0.25, None),
        (8, "S052", "", 0.08, None),
        (10, "S054", "", 0.10, None),
        (11, "S055", "내려놓고", 0, None),
        (13, "S061", "", 0.20, None),
        (14, "S063", "자르는데", -0.08, "S064"),
        (15, "S076", "", 0.14, None),
        (16, "S082", "", 0.34, None),
        (2, "S073", "바스락", 0, None),
    ):
        shot = timing[sid]
        at = (cue(sid, word) if word else shot["start"]) + delay
        end = timing[limit or sid]["end"]
        if at >= stop or end <= start:
            continue
        segment = load_audio(sfx(number))[:round((end - at) * SR)]
        peak = -0.691 + 10 * np.log10(blocks(segment).max() + 1e-15)
        put(segment, at, 10 ** ((voice_level - 24 + 5 - peak) / 20), 0.015, 0.12)

    pre, target = out / "assets/audio/mix_pre.wav", out / "assets/audio/mix.wav"
    sf.write(pre, master, SR, subtype="FLOAT")
    measured, _ = measure(pre)
    gain = MASTER_I - measured
    for _ in range(4):
        # AAC 인코딩과 보간 피크를 위해 0.65dB의 여유를 둔다.
        ceiling = 10 ** ((MASTER_TP - 0.65) / 20)
        command("ffmpeg", "-v", "error", "-y", "-i", pre, "-af",
                f"volume={gain:.4f}dB,alimiter=limit={ceiling:.6f}:attack=5:release=50:level=0:latency=1",
                "-ar", SR, "-c:a", "pcm_s16le", target)
        loudness, peak = measure(target)
        if abs(loudness - MASTER_I) <= 0.12 and peak < MASTER_TP:
            break
        gain += MASTER_I - loudness
    pre.unlink()
    return dict(narration=round(voice_level, 2), i=loudness, tp=peak, gain=round(gain, 2))


# 화면 컴포지션. 모든 움직임은 정지된 GSAP 타임라인에서 시각으로 재생된다.
FONT_CSS = """
@font-face{font-family:PB;src:url('assets/fonts/Paperlogy-8ExtraBold.ttf')}
@font-face{font-family:PM;src:url('assets/fonts/Paperlogy-5Medium.ttf')}
@font-face{font-family:Pretendard;src:url('assets/fonts/Pretendard-Medium.otf');font-weight:500}
"""


def composition(name, contents, js, style=""):
    return f"""<template>
<style>
#root{{position:absolute;inset:0;overflow:hidden;}}
{style}
</style>
<div id="root" data-composition-id="{name}" data-width="{WIDTH}" data-height="{HEIGHT}">
{contents}
</div>
<script>
const tl = gsap.timeline({{paused:true}});
{chr(10).join(js)}
window.__timelines["{name}"] = tl;
</script>
</template>
"""


def clip_attrs(name, start, duration, track=1):
    return f'id="{name}" class="clip" data-start="{start:.6f}" data-duration="{duration:.6f}" data-track-index="{track}"'


def tween(js, name, a, b, duration, start, ease="power2.out"):
    js.append(f'tl.fromTo("#{name}", {json.dumps(a)}, '
              f'{json.dumps(dict(b, duration=round(duration, 4), ease=ease))}, {start:.4f});')


def move_to(js, name, target, duration, start, ease="power2.out"):
    js.append(f'tl.to("#{name}", {json.dumps(dict(target, duration=round(duration, 4), ease=ease))}, {start:.4f});')


def still_image(sid, name=None, cls=""):
    return f'<img id="{name or f"img-{sid}"}" class="{cls}" src="assets/img/{sid}.jpg" alt="">'


# 위치는 최종 1920×1080 그림 기준. 바탕 그림 전체를 밝히지 않고 해당 빛만 움직인다.
LIGHTS = {
    # 중심 x,y, 반경 x,y, 색, 처음/끝 불투명도, 이동 x,y
    "S001": (1120, 489, 425, 243, "#110D11", .87, 0, 0, 8),
    "S012": (1187, 343, 420, 388, "#EAB168", .04, .17, -120, 39),
    "S016": (700, 323, 306, 300, "#FFC178", .01, .15, 19, 34),
    "S017": (475, 316, 278, 246, "#F8B668", .025, .12, 15, 10),
    "S044": (1296, 652, 310, 112, "#FFC27D", .035, .22, -23, -15),
    "S054": (1408, 795, 575, 83, "#F1D3AA", .065, .22, 85, -35),
    "S058": (902, 447, 143, 22, "#25282A", .01, .20, 12, 17),
    "S072": (970, 380, 145, 48, "#FFCB83", .05, .20, 34, 12),
    "S093": (1310, 126, 100, 78, "#FFD096", .04, .19, 27, -19),
    "S097": (1417, 976, 548, 107, "#131C24", .06, .58, 110, 9),
}


def glow(name, x, y, rx, ry, color, extra=""):
    return (f'<span id="{name}" class="light" style="left:{x - rx}px;top:{y - ry}px;width:{rx * 2}px;'
            f'height:{ry * 2}px;background:radial-gradient(ellipse,{color},transparent 71%);{extra}"></span>')


def masked_picture(name, sid, x, y, rx, ry):
    # 같은 그림의 국소 부분을 부드러운 타원으로 잘라 물체 주변 붓터치를 보존한다.
    return (f'<span id="{name}" class="light" style="left:{x-rx}px;top:{y-ry}px;width:{rx*2}px;height:{ry*2}px;'
            f'background:url(assets/img/{sid}.jpg) {-x+rx}px {-y+ry}px / {WIDTH}px {HEIGHT}px;'
            'mask-image:radial-gradient(ellipse,#000 52%,transparent 72%)"></span>')


def picture_fx(sid, duration, at, js, cue_at):
    name = f"fx-{sid}"
    body = []
    if sid in LIGHTS:
        x, y, rx, ry, color, opacity0, opacity1, dx, dy = LIGHTS[sid]
        body.append(glow(name, x, y, rx, ry, color, "rotate:30deg" if sid == "S058" else ""))
        delay = 0.12 if sid == "S001" else 0.0
        tween(js, name, {"opacity": opacity0}, {"opacity": opacity1, "x": dx, "y": dy},
              min(duration * .8, 1.05) if sid == "S001" else duration * (.49 if sid in {"S017", "S072"} else .82),
              at + delay, "sine.inOut")
        if sid in {"S017", "S072"}:
            move_to(js, name, {"opacity": opacity0 + .015, "x": dx / 2, "y": dy / 2},
                    duration * .38, at + duration * .49, "sine.inOut")
    if sid == "S011":
        # 창틀 그림자가 왼쪽 상에서 옅어지는 동안 오른쪽 상에 등빛이 모인다.
        morning, evening = f"{name}-morning", f"{name}-evening"
        body.append(glow(morning, 480, 332, 288, 162, "#344451", "rotate:-13deg"))
        body.append(glow(evening, 1455, 246, 240, 178, "#FFC581"))
        tween(js, morning, {"opacity": .21, "x": 0, "y": 0}, {"opacity": .025, "x": 155, "y": 54},
              duration * .84, at, "sine.inOut")
        tween(js, evening, {"opacity": .025, "x": 0, "y": 0}, {"opacity": .22, "x": -110, "y": 112},
              duration * .84, at + duration * .08, "sine.inOut")
    elif sid == "S007":
        body.append(glow(name, 1440, 195, 183, 132, "#19222A", "rotate:-8deg"))
        flash = at + min(1.26, duration / 2)
        tween(js, name, {"opacity": 0}, {"opacity": .37}, .075, flash, "none")
        move_to(js, name, {"opacity": 0}, .12, flash + .075, "sine.out")
    elif sid == "S005":
        rings = []
        for index in range(5):
            ring = f"ripple-{index}"
            rings.append(f'<ellipse id="{ring}" cx="0" cy="0" rx="91" ry="39" '
                         'stroke="#FFD9A3" stroke-width="3" fill="none" opacity="0"/>')
            begin = at + .12 + index * .34
            tween(js, ring, {"opacity": .31, "scale": .15}, {"opacity": 0, "scale": 1.45},
                  1.1, begin, "power1.out")
        glints = []
        for index in range(6):
            glint = f"water-{index}"
            glints.append(f'<path id="{glint}" d="M1204 199l-5 16" stroke="#FFE6B7" stroke-width="2.5" '
                          'stroke-linecap="round" opacity="0"/>')
            begin = at + .10 + index * .23
            move_to(js, glint, {"keyframes": [
                {"opacity": .42, "x": -9, "y": 36, "duration": .08},
                {"opacity": 0, "x": -58, "y": 220, "duration": .44},
            ]}, .52, begin, "none")
        body.append(f'<svg class="local-svg" viewBox="0 0 {WIDTH} {HEIGHT}">'
                    f'<g transform="translate(1135 459) rotate(-19)">{"".join(rings)}</g>{"".join(glints)}</svg>')
        body.append(glow(name, 1150, 394, 128, 56, "#FFF1D1", "rotate:64deg;filter:blur(10px)"))
        tween(js, name, {"opacity": 0, "scale": .75}, {"opacity": .11, "x": -33, "y": -118, "scale": 1.1},
              duration * .39, at + duration * .51, "sine.out")
    elif sid == "S006":
        # 현관문에서 든 햇빛 안의 먼지 열 알을 조금씩 움직인다.
        particles = [(563, 979), (645, 921), (730, 910), (832, 861), (908, 855),
                     (1031, 796), (1090, 737), (1198, 730), (1290, 657), (1341, 630)]
        elements = []
        for index, (x, y) in enumerate(particles):
            mote = f"mote-{index}"
            elements.append(f'<circle id="{mote}" cx="{x}" cy="{y}" r="{2.4 + index % 3 * .7}" fill="#FFFAE5" opacity="0"/>')
            delay = (index % 4) * .11
            tween(js, mote, {"opacity": 0}, {"opacity": .48}, .65, at + delay, "sine.inOut")
            move_to(js, mote, {"x": 13 + index % 3 * 4, "y": -23 - index % 5 * 4},
                    duration * .9, at + delay, "none")
            move_to(js, mote, {"opacity": 0}, .7, at + duration * .66 + delay, "sine.inOut")
        body.append(f'<svg class="local-svg" viewBox="0 0 {WIDTH} {HEIGHT}">{"".join(elements)}</svg>')
    elif sid == "S052":
        body.append(masked_picture(name, sid, 1595, 625, 172, 163))
        hit = max(0, cue_at("전화가") - .10)
        for index, x in enumerate((4, -4, 3, -3, 2, 0)):
            move_to(js, name, {"x": x}, .054, at + hit + index * .054, "sine.inOut")
    elif sid == "S053":
        # 모니터 원근에 맞춰 안쪽 줄 영역만 가렸다가 위에서부터 열어 준다.
        lines = []
        screen_rows = ((1348, 233, 1581, 178), (1343, 260, 1579, 214), (1339, 288, 1575, 247),
                       (1335, 317, 1570, 281), (1331, 346, 1565, 315), (1328, 375, 1561, 350),
                       (1324, 405, 1557, 384))
        for index, (x_left, y_left, x_right, y_right) in enumerate(screen_rows):
            row = f"mail-{index}"
            lines.append(f'<path id="{row}" d="M{x_left} {y_left}L{x_right} {y_right}" '
                         'stroke="#C7C0B5" stroke-width="19" stroke-linecap="round" opacity="0"/>')
            tween(js, row, {"opacity": 0}, {"opacity": .65}, .22, at + .22 + index * .24)
        body.append(f'<svg class="local-svg" viewBox="0 0 {WIDTH} {HEIGHT}"><defs>'
                    '<linearGradient id="mail-screen" x2="0" y2="1"><stop stop-color="#EEE5D7"/>'
                    '<stop offset="1" stop-color="#E3D7C4"/></linearGradient></defs>'
                    '<path d="M1338 208 1599 136 1566 414 1307 434Z" '
                    f'fill="url(#mail-screen)" opacity=".97"/>{"".join(lines)}</svg>')
    elif sid == "S062":
        body.append(f'<img id="{name}" class="patch" src="assets/img/{sid}-patch.png" '
                    'style="left:981px;top:741px;width:301px;height:86px" alt="">')
        tween(js, name, {"opacity": 0}, {"opacity": .92},
              duration * .88, at, "sine.inOut")
    elif sid == "S064":
        body.append(glow(name, 1148, 339, 20, 14, "#FFF0CF"))
        tween(js, name, {"opacity": 0}, {"opacity": .54}, .45, at + duration * .37, "sine.inOut")
        move_to(js, name, {"opacity": .04}, .75, at + duration * .37 + .45, "sine.inOut")
    elif sid == "S074":
        body.append(masked_picture(name, sid, 890, 475, 236, 108))
        tween(js, name, {"x": -9, "y": 3}, {"x": 0, "y": 0}, .48, at, "power2.out")
    return "".join(body)


PIC_STYLE = """
.picture{position:absolute;inset:0;overflow:hidden;}
.picture img,.picture video,.full-art{display:block;width:1920px;height:1080px;object-fit:cover;}
.picture .layer{position:absolute;inset:0;overflow:hidden;}
.picture .patch{position:absolute;max-width:none;}
.light{position:absolute;display:block;pointer-events:none;}
.local-svg{position:absolute;inset:0;width:1920px;height:1080px;pointer-events:none;}
"""


def picture(out, shot, stamp, cue, overlap=0, tail=0):
    sid = shot["id"]
    duration = stamp["dur"] + tail
    name = f"shot-{sid.lower()}"
    js = []
    if sid in VIDEOS:
        media = (f'<video {clip_attrs(f"video-{sid}", 0, duration)} '
                 f'src="assets/video/{sid}.mp4" muted playsinline data-has-audio="false"></video>')
    else:
        media = still_image(sid)
    def local_word(word):
        return max(0, cue(sid, word) - stamp["start"])

    extras = picture_fx(sid, duration, 0, js, local_word)
    if not extras and sid not in VIDEOS:
        tween(js, f"img-{sid}", {"scale": 1}, {"scale": 1.02}, duration, 0, "none")
    style = PIC_STYLE
    if sid in {"S067", "S068"}:
        extras += comparison_overlay(sid, local_word, js)
        style += GRAPH_STYLE + ".graph.comparison{background:transparent;}"
    if sid == "S001":
        tween(js, f"layer-{sid}", {"opacity": 0}, {"opacity": 1}, LEAD, 0, "none")
    if sid == "S097":
        tween(js, f"layer-{sid}", {"opacity": 1}, {"opacity": 0}, FADE_END, duration - FADE_END, "none")
    if overlap:
        tween(js, f"layer-{sid}", {"opacity": 0}, {"opacity": 1}, overlap, 0, "none")
    contents = (f'<div class="picture"><div id="layer-{sid}" class="layer" data-layout-allow-overlap data-layout-allow-overflow>'
                f'{media}{extras}</div></div>')
    write(out / "compositions" / f"{name}.html", composition(name, contents, js, style))
    return name


GRAPH_STYLE = FONT_CSS + f"""
.graph{{position:absolute;inset:0;background:{CREAM};color:{INK};}}
.graph svg{{position:absolute;inset:0;width:{WIDTH}px;height:{HEIGHT}px;overflow:visible;}}
.graph text{{fill:currentColor;font-family:PM,sans-serif;}}
.graph .large{{font-family:PB,sans-serif;}}
.graph .accent{{color:{VERM};}}
.graph .line{{stroke:currentColor;fill:none;stroke-width:4;stroke-linecap:round;stroke-linejoin:round;}}
.graph .fine{{stroke-width:2.5;}}
.graph .quiet{{opacity:.52;}}
.graph .fill{{fill:currentColor;}}
.graph .cream{{fill:{CREAM};}}
.graph .tag{{fill:none;stroke:currentColor;stroke-width:2;}}
"""


def label(text, x, y, size=43, anchor="start", large=False, extra=""):
    mode = "large" if large else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" '
            f'class="{mode} {extra}">{html.escape(text)}</text>')


def line(x1, y1, x2, y2, style=""):
    return f'<path class="line {style}" d="M{x1} {y1}L{x2} {y2}"/>'


def dot(x, y, radius=9):
    return f'<circle class="fill" cx="{x}" cy="{y}" r="{radius}"/>'


def comparison_overlay(sid, local_word, js):
    # 두 샷에 같은 틀을 두고, 두 줄은 각각의 내레이션에 맞춰 그린다.
    frame = f"compare-frame-{sid}"
    evening = 1540
    parts = [f'<g id="{frame}">',
             f'<rect width="{WIDTH}" height="{HEIGHT}" class="cream" opacity=".26"/>',
             '<rect x="192" y="658" width="1536" height="159" rx="12" class="cream" opacity=".91"/>',
             label("두 날", 240, 697, 32, large=True),
             label("마지막 식사부터", 740, 697, 28, extra="quiet"),
             label("저녁", evening, 697, 34, "middle", True, "accent"),
             line(evening, 711, evening, 800, "accent fine"), '</g>']
    if sid == "S067":
        tween(js, frame, {"opacity": 0}, {"opacity": 1}, .35, local_word("두 날"))
    else:
        rows = (("오래 굶은 뒤의 저녁", "오래 굶은", 740, 737),
                ("막 먹은 뒤의 저녁", "막 먹은", 1260, 790))
        for index, (text, word, x, y) in enumerate(rows):
            row = f"compare-row-{index}"
            length = evening - x
            parts.append(f'<g id="{row}" opacity="0">{label(text, 240, y + 13, 44, large=True)}'
                         f'{dot(x, y, 6)}</g>')
            parts.append(f'<path id="{row}-span" class="line" d="M{x} {y}H{evening}" '
                         f'stroke-dasharray="{length}" stroke-dashoffset="{length}"/>')
            parts.append(f'<g id="{row}-end" class="accent" opacity="0">{dot(evening, y, 7)}</g>')
            enter = local_word(word)
            tween(js, row, {"opacity": 0, "y": 7}, {"opacity": 1, "y": 0}, .30, enter)
            draw_time = .46 if index == 0 else .31
            tween(js, f"{row}-span", {"strokeDashoffset": length}, {"strokeDashoffset": 0}, draw_time, enter)
            tween(js, f"{row}-end", {"opacity": 0}, {"opacity": 1}, .15, enter + draw_time - .04)
    return ('<div class="graph comparison" data-layout-allow-overlap>'
            f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" role="img">{"".join(parts)}</svg></div>')


def symbol(kind, x, y, size=90):
    return (f'<image href="assets/icons/{kind}.png" x="{x - size / 2:g}" y="{y - size / 2:g}" '
            f'width="{size}" height="{size}" preserveAspectRatio="xMidYMid meet"/>')


def fasting_bars():
    rows = []
    for index, kind in enumerate(("sun", "moon")):
        y = 355 + index * 235
        endpoint = symbol(kind, 1462, y)
        if kind == "moon":
            endpoint += line(1429, y + 55, 1495, y + 55, "accent")
        rows.append(line(635, y, 1382, y) + symbol("meal", 574, y) + endpoint)
    return rows


def graphic(out, sid, duration, local_word):
    number = int(sid[1:])
    name = f"shot-{sid.lower()}"
    svg, js = [], []

    def layer(key, content, enter=None, under=None, x=0, color=""):
        lid = f"{sid}-{key}"
        elements = [content]
        if under:
            ux, uy, width = under
            ul = f"{lid}-underline"
            elements.append(f'<path id="{ul}" d="M{ux} {uy}h{width}" class="line {"accent" if enter is not None else "quiet fine"}" pathLength="1"/>')
            if enter is not None:
                tween(js, ul, {"strokeDasharray": "1 1", "strokeDashoffset": 1},
                      {"strokeDashoffset": 0}, .3, enter)
        svg.append(f'<g id="{lid}" class="{color}">{"".join(elements)}</g>')
        if enter is not None:
            tween(js, lid, {"opacity": 0, "y": 18, "x": x}, {"opacity": 1, "y": 0, "x": 0}, .3, enter)
        return lid

    def at(word):
        return min(max(0.02, local_word(word)), max(0.02, duration - .38))

    if 19 <= number <= 24:
        layer("day24", label("24시간", 650, 285, 120, "middle", True),
              at("24시간") if number == 19 else None, under=(492, 309, 316) if number == 19 else None)
        if number >= 20:
            arrow = line(915, 246, 1005, 246) + line(1005, 246, 984, 224) + line(1005, 246, 984, 268)
            layer("shorter", arrow + label("20시간", 1258, 285, 120, "middle", True),
                  at("20시간") if number == 20 else None, under=(1099, 309, 318) if number == 20 else None)
        if number >= 21:
            # 두 날의 기상·끼니·수면 사이 간격을 동일하게 유지한다.
            for index, x in enumerate((690, 855, 1070, 1285, 1500)):
                kind = ("sun", "meal", "meal", "meal", "bed")[index]
                for row in range(1 + (number >= 22)):
                    y = 437 + row * 144
                    if index == 0:
                        layer(f"day{row}", label("첫날" if row == 0 else "다음 날", 334, y + 12) +
                              line(690, y, 1500, y, "fine quiet"), .10 if number == 21 + row else None)
                    content = f'<circle cx="{x}" cy="{y}" r="49" class="cream"/>' + symbol(kind, x, y)
                    if number == 22 and (row, index) == (1, 1):
                        content += line(x - 29, y + 48, x + 29, y + 48, "accent")
                    if row == 0 and index in {0, 1, 4}:
                        content += label({0: "기상", 1: "끼니", 4: "수면"}[index], x, y + 77, 29, "middle")
                    layer(f"mark{row}-{index}", content, .16 + index * .46 if number == 21 + row else None)
        if number >= 23:
            for row, title in enumerate(("실험 일정", "몸의 시간")):
                y = 673 + row * 96
                layer(f"clock-label-{row}", label(title, 334, y + 12) + line(672, y, 1516, y, "fine quiet"),
                      at("4시간") if number == 23 else None)
                start_x = 880
                ticks = "".join(line(x, y - 11, x, y + 11, "fine") for x in range(start_x, 1457, 96))
                if row == 0:
                    ticks += f'<circle cx="1168" cy="{y}" r="42" class="cream"/>' + symbol("meal", 1168, y, 72)
                    ticks += line(1144, y + 40, 1192, y + 40, "accent")
                group = layer(f"ticks-{row}", ticks, at("4시간") if number == 23 else None)
                if number == 24 and row == 0:
                    tween(js, group, {"x": 0}, {"x": -96}, .54, .55, "sine.inOut")
                    move_to(js, group, {"x": -192}, .54, 1.42, "sine.inOut")
                    layer("shift", label("−4시간", 740, 638, 34, "middle"), 1.0)

    elif number == 25:
        for index, row in enumerate(fasting_bars()):
            layer(f"fast-{index}", row, at("공복") + index * .22)

    elif number in {26, 27, 28, 29, 30, 38, 39, 40, 41, 46, 47}:
        # S026에서 잡은 좌표는 실험 설명, 결과와 한계까지 이어 쓴다.
        upper_enter = None
        if number == 26:
            upper_enter = at("위 줄은")
            previous = layer("fasting-bars", "".join(fasting_bars()))
            js.append(f'tl.set("#{previous}", {{opacity: 0}}, {upper_enter:.4f});')
        two = number >= 28
        results = number in {39, 40, 41, 46, 47}
        lower = number >= 27
        y_top, y_lower = 366, 612
        a0, a1, b0, b1 = 690, 984, 1264, 1558
        upper = label("밥 먹고 지난 시간", 248, y_top + 14, 48, large=True)
        upper += line(a0, y_top, 1653, y_top, "fine quiet")
        upper += "".join(line(x, y_top - 10, x, y_top + 10, "fine quiet") for x in range(a0, 1653, 49))
        layer("elapsed", upper, upper_enter, under=(248, 397, 340))
        top_label = "같은 경과"
        for index, (x0, x1) in enumerate(((a0, a1), (b0, b1))):
            if index and not two:
                continue
            enter = at("똑같이") if number == 28 and index else upper_enter
            layer(f"elapsed-{index}", line(x0, y_top, x1, y_top) + dot(x1, y_top, 7)
                  + symbol("meal", x0, y_top - 54), enter)
            if two:
                layer(f"same-{index}", label(top_label, (x0 + x1) / 2, y_top - 69, 36, "middle"),
                      at("똑같이") if number == 28 else None)
        if 28 <= number <= 30:
            x = a0 if number <= 29 else b0
            spot = layer("current-meal", f'<circle cx="{x}" cy="{y_top-54}" r="51" class="cream"/>'
                         + symbol("meal", x, y_top - 54)
                         + line(x - 24, y_top - 4, x + 24, y_top - 4, "accent"),
                         at("똑같이") if number == 28 else None)
            if number == 29:
                tween(js, spot, {"x": 0}, {"x": b0 - a0}, .38, at("저녁에"), "sine.inOut")
        if lower:
            layer("bodytime", label("몸의 시간", 248, y_lower + 14, 48, large=True) +
                  line(a0, y_lower, 1653, y_lower, "fine") +
                  symbol("sun", a1, y_lower + 51) + symbol("moon", b1, y_lower + 51) +
                  label("아침", a1, y_lower + 126, 36, "middle") + label("저녁", b1, y_lower + 126, 36, "middle"),
                  at("아래 줄은") if number == 27 else None, under=(248, y_lower + 33, 190))
        if two:
            layer("am-link", line(a1, y_top + 13, a1, y_lower, "fine") + dot(a1, y_lower, 8),
                  at("아침에") if number == 28 else None)
        if number >= 29:
            layer("pm-link", line(b1, y_top + 13, b1, y_lower, "fine") + dot(b1, y_lower, 8),
                  at("저녁에") if number == 29 else None)
        if number == 38:
            layer("read-am", line(a1 - 42, y_lower + 123, a1 + 42, y_lower + 123, "fine"), .25)
        if results:
            layer("average", label("참가자 평균", 248, 737, 35), at("평균") if number == 39 else None)
            # 평균 수치가 등장하면 시간대 이름을 유지하고 그 아래에 값을 붙인다.
            result_class = "large quiet" if number == 47 else "large"
            layer("minimum", label("최저 7:50", a1, 795, 47, "middle", True, result_class),
                  at("아침 8시") if number == 39 else None)
            if number >= 40:
                layer("maximum", label("최고 19:50", b1, 795, 47, "middle", True, result_class),
                      at("저녁 8시") if number == 40 else None,
                      color="accent" if number in {40, 41} else "")
        if number in {46, 47}:
            for index, (text, keyword, x, width) in enumerate(
                (("참가자 11명 평균", "11명", 248, 380), ("호르몬 미측정", "호르몬", 654, 345))
            ):
                tag = f'<rect x="{x}" y="155" width="{width}" height="76" rx="7" class="tag"/>'
                layer(f"tag-{index}", tag + label(text, x + width / 2, 207, 40, "middle", True),
                      at(keyword) if number == 46 else None,
                      color="accent" if number == 47 and index == 1 else "")

    elif number == 84:
        a, b = 810, 1450
        chart = label("배고픔", 275, 365, 66, large=True)
        chart += line(650, 464, 1600, 464, "fine quiet")
        chart += '<path d="M810 431 C1005 431 1189 292 1450 277" class="line accent"/>'
        chart += dot(a, 431) + f'<g class="accent">{dot(b, 277)}</g>'
        chart += symbol("sun", a, 517) + symbol("moon", b, 517)
        chart += label("아침", a, 598, 34, "middle") + label("저녁", b, 598, 34, "middle")
        layer("hunger", chart, at("배고픔"))
        bars = label("섭취 열량", 275, 678, 59, large=True) + label("뚜렷한 시간대별 변화 없음", 275, 740, 35)
        for x in (a, b):
            bars += f'<rect x="{x - 52}" y="648" width="104" height="108" rx="2" class="fill" opacity=".71"/>'
        layer("intake", bars + line(650, 756, 1600, 756, "fine"), at("그만큼"), under=(275, 695, 235))

    elif number == 90:
        # S089의 시계를 유지하고 아래 빈 벽·냉장고 자리에 크림색 설명판을 놓는다.
        panel = '<rect x="883" y="282" width="898" height="483" rx="13" class="cream" opacity=".96"/>'
        layer("panel", panel, max(0, at("먹고") - .18))
        entries = (("밥 먹고 지난 시간", "먹고", 451), ("몸의 시간", "몸이", 658))
        for index, (text, kw, y) in enumerate(entries):
            entry = label(text, 959, y - 67, 48, large=True) + line(965, y, 1688, y, "fine")
            entry += "".join(line(x, y - 10, x, y + 10, "fine quiet") for x in range(965, 1690, 60))
            if index == 0:
                entry += symbol("meal", 1018, y + 50, 76) + line(1018, y, 1596, y)
            entry += f'<g class="{"accent" if index else ""}">{dot(1596 if index == 0 else 1386, y)}</g>'
            layer(f"clock-row-{index}", entry, at(kw), under=(960, y - 50, 310 if index == 0 else 174))
    else:
        raise ValueError(f"도식이 없는 샷 {sid}")

    image = still_image("S089", "wall-clock", "full-art") if number == 90 else ""
    contents = (f'<div class="graph" data-layout-allow-overlap>{image}'
                f'<svg viewBox="0 0 {WIDTH} {HEIGHT}" role="img">{"".join(svg)}</svg></div>')
    write(out / "compositions" / f"{name}.html", composition(name, contents, js, GRAPH_STYLE))
    return name


# 그림 위 글자: (큰 글자, 추가 작은 글자, 낭독 기준, 왼쪽, 위쪽).
# 각 위치는 원본의 주 피사체와 자막 띠 사이의 빈 곳을 보고 정했다.
NOTE_POSITIONS = {
    "S011": ("2013", "", "2013년", 785, 70),
    "S033": ("11명 분석", "", "11명", 1252, 725),
    "S036": ("심부 체온", "", "체온", 187, 122),
    "S037": ("심부 체온", "생체 시각", "몸이", 740, 597),
    "S042": ("섭취 열량", "", "열량", 1336, 120),
    "S043": ("섭취 열량", "뚜렷한 시간대별\n변화 없음", "뚜렷하게", 116, 145),
    "S092": ("지금 몇 시일까?", "", "지금", 409, 160),
}

# 샷 리스트의 화면 글자에 맞춘 낭독 기준, 왼쪽, 위쪽, 글자 크기.
SHOT_NOTE_POSITIONS = {
    "S065": ("허전하다는", 1290, 53, 74),
    "S066": ("보이고", 192, 126, 83),
    "S076": ("아침에는", 174, 264, 100),
    "S077": ("밤에는", 185, 259, 100),
    "S080": ("몇 시에", 339, 214, 76),
    "S087": ("내 의지만", 948, 194, 64),
}

NOTE_STYLE = FONT_CSS + f"""
.note{{position:absolute;}}
.note .big{{font-family:PB,sans-serif;font-size:var(--note-size);line-height:1.12;white-space:nowrap;}}
.note .big.multiline{{text-align:center;}}
.note .small{{font-family:PM,sans-serif;font-size:44px;line-height:1.25;margin-top:15px;white-space:pre;}}
.note .row{{overflow:hidden;padding:5px 14px;margin-left:-14px;}}
.note .dark{{color:{CREAM};text-shadow:0 2px 9px #17161A,0 0 14px #17161A;}}
.note .light-text{{color:{INK};text-shadow:0 0 5px {CREAM};}}
.note .light-text .big{{color:{VERM};}}
.note .underline{{background:{VERM};height:6px;transform-origin:0 50%;margin-top:4px;}}
"""

CAPTION_STYLE = FONT_CSS + f"""
.caption{{position:absolute;left:0;right:0;bottom:94px;text-align:center;}}
.caption span{{display:inline-block;max-width:1500px;padding:9px 28px 12px;border-radius:6px;
  background:rgba(18,16,14,.67);color:{CREAM};font:500 53px/1.30 Pretendard,sans-serif;
  letter-spacing:-.012em;word-break:keep-all;text-wrap:balance;}}
"""


def note_layout(out, shots, timing, start, cue):
    contents, js, report = [], [], []
    font = ImageFont.truetype(FONTS / FONT_NAMES[1], 100)
    small_font = ImageFont.truetype(FONTS / FONT_NAMES[2], 44)
    for shot in shots:
        sid = shot["id"]
        if sid in SHOT_NOTE_POSITIONS:
            word, x, y, size = SHOT_NOTE_POSITIONS[sid]
            big, small = shot["label"], ""
        elif sid in NOTE_POSITIONS:
            big, small, word, x, y = NOTE_POSITIONS[sid]
            size = 100
        else:
            continue
        end = timing[sid]["end"] - start
        shot_start = timing[sid]["start"] - start
        enter = max(shot_start, min(cue(sid, word) - start, end - .67))
        first = shot_start if small else max(shot_start, enter - .025)
        big_lines = big.replace(" 탓하지", "\n탓하지", 1).splitlines() if sid == "S087" else [big]
        big_font = font.font_variant(size=size)
        big_width = math.ceil(max(big_font.getlength(line) for line in big_lines))
        row_width = max(big_width, *(math.ceil(small_font.getlength(line)) for line in small.split("\n")))
        with Image.open(out / "assets/img" / f"{sid}.jpg") as image:
            text_height = math.ceil(1.12 * size * len(big_lines)) + 11 + 65 * len(small.splitlines())
            crop = image.crop((x, y, x + row_width, y + text_height)).convert("L")
            dark = float(np.mean(crop)) < 150
        style = "dark" if dark else "light-text"
        ident = f"note-{sid}"
        big_markup = "<br>".join(html.escape(line) for line in big_lines)
        multiline = " multiline" if len(big_lines) > 1 else ""
        markup = f'<div class="row"><div id="{ident}-big" class="big{multiline}">{big_markup}</div></div>'
        markup += f'<div id="{ident}-underline" class="underline" style="width:{big_width}px"></div>'
        if small:
            markup += f'<div class="row"><div id="{ident}-small" class="small">{html.escape(small)}</div></div>'
        contents.append(f'<div {clip_attrs(ident, first, end - first)} style="position:absolute;left:{x}px;top:{y}px">'
                        f'<div class="note" style="width:{row_width}px;--note-size:{size}px">'
                        f'<div id="{ident}-inside" class="{style}">{markup}</div></div></div>')
        if small:
            tween(js, f"{ident}-small", {"yPercent": 106}, {"yPercent": 0}, .3, enter, "power3.out")
        else:
            tween(js, f"{ident}-big", {"yPercent": 106}, {"yPercent": 0}, .3, enter, "power3.out")
            tween(js, f"{ident}-underline", {"scaleX": 0}, {"scaleX": 1}, .3, enter)
        tween(js, f"{ident}-inside", {"opacity": 1}, {"opacity": 0}, .2, end - .38, "power1.in")
        report.append(dict(shot=sid, big=big, small=small, start=enter, end=end, x=x, y=y, width=row_width, dark=dark))
    if contents:
        write(out / "compositions/notes.html", composition("notes", "\n".join(contents), js, NOTE_STYLE))
    return report


def captions_layout(out, captions, start, stop):
    contents, js = [], []
    for index, cap in enumerate(captions):
        a, b = max(cap["start"], start) - start, min(cap["end"], stop) - start
        if a >= b:
            continue
        ident = f"cap-{index:03}"
        contents.append(f'<div {clip_attrs(ident, a, b - a)}><div class="caption">'
                        f'<span id="{ident}-text">{html.escape(cap["text"])}</span></div></div>')
        f = min(.12, (b - a) / 3)
        tween(js, f"{ident}-text", {"opacity": 0}, {"opacity": 1}, f, a)
        js.append(f'tl.to("#{ident}-text", {{opacity:0,duration:{f:.5f},ease:"power1.in"}}, {b - f:.5f});')
    write(out / "compositions/captions.html", composition("captions", "\n".join(contents), js,
                                                           CAPTION_STYLE + "#root>.clip{position:absolute;inset:0}"))


def host(name, start, duration, lane, z, kind="graphics"):
    return (f'<div {clip_attrs(f"h-{name}", start, duration, lane)} data-composition-id="{name}" '
            f'data-composition-src="compositions/{name}.html" data-track-kind="{kind}" '
            f'data-width="{WIDTH}" data-height="{HEIGHT}" style="z-index:{z}"></div>')


def index_html(out, shots, timing, start, stop, captions, intro, cue):
    ids = [shot["id"] for shot in shots]
    hosts = []
    for index, shot in enumerate(shots):
        sid = shot["id"]
        stamp = timing[sid]
        at = stamp["start"] - start
        if sid in INTRO_SHOTS:
            continue
        has_dissolve = index > 0 and "디졸브" in shot["motion"]
        overlap = DISSOLVE if has_dissolve else 0
        # S047 도식을 S048이 올라오는 동안 유지한다.
        next_dissolve = index + 1 < len(shots) and "디졸브" in shots[index + 1]["motion"]
        tail = DISSOLVE if next_dissolve else 0
        if sid in MG:
            name = graphic(out, sid, stamp["dur"] + tail, lambda word: cue(sid, word) - stamp["start"])
        else:
            name = picture(out, shot, stamp, cue, overlap, tail)
        # 컷은 같은 레인, 겹치는 디졸브의 들어오는 그림은 별도 레인을 쓴다.
        hosts.append(host(name, at, stamp["dur"] + tail, 2 if overlap else 1, index + 1))

    if any(sid in ids for sid in INTRO_SHOTS):
        first, last = timing["S009"]["start"], timing["S010"]["end"]
        a, b = max(first, start), min(last, stop)
        if a > first:
            # S010부터 시험할 때 공용 8초 타임라인의 후반부터 읽는다.
            path = out / "compositions/intro.html"
            orig = path.read_text(encoding="utf-8")
            offset = a - first
            ref = re.search(r'window\.__timelines\["intro"\]\s*=\s*tl;', orig)
            if not ref:
                raise ValueError("공용 인사 타임라인을 찾을 수 없습니다.")
            replacement = (f'const cut = gsap.timeline({{paused:true}});'
                           f'cut.fromTo(tl,{{time:{offset:.6f}}},{{time:{b-first:.6f},'
                           f'duration:{b-a:.6f},ease:"none"}},0);window.__timelines["intro"]=cut;')
            write(path, orig[:ref.start()] + replacement + orig[ref.end():])
        hosts.append(host("intro", a - start, b - a, 3, 110))
        # S011의 컷 전까지 밝은 배경을 유지하며 공용 로고만 서서히 사라진다.
        first_fade = max(0, last - intro["fade_out"] - start)
        last_fade = b - start
        if last_fade > first_fade:
            # 투명해지는 공용 인사 아래에 흰 바탕을 둔다.
            hosts.append(f'<div {clip_attrs("intro-white", first_fade, last_fade - first_fade, 4)} '
                         'style="position:absolute;inset:0;z-index:109;background:white"></div>')

    duration = stop - start
    notes = note_layout(out, shots, timing, start, cue)
    if notes:
        hosts.append(host("notes", 0, duration, 5, 111))
    captions_layout(out, captions, start, stop)
    hosts.append(host("captions", 0, duration, 6, 112, "captions"))
    write(out / "index.html", f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width={WIDTH},height={HEIGHT}">
<title>먹는마음 · 밤에 더 배고픈 건 의지 탓일까?</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
*{{box-sizing:border-box;margin:0;padding:0;}}
body{{width:{WIDTH}px;height:{HEIGHT}px;overflow:hidden;background:#000;}}
#root{{position:relative;width:100%;height:100%;overflow:hidden;}}
#root>[data-composition-src]{{position:absolute;inset:0;}}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{duration:.6f}"
     data-width="{WIDTH}" data-height="{HEIGHT}" data-fps="{FPS}">
{chr(10).join(hosts)}
<audio {clip_attrs("mix", 0, duration, 10)} src="assets/audio/mix.wav" data-media-start="0" data-volume="1"></audio>
</div>
<script>window.__timelines["main"] = gsap.timeline({{paused:true}});</script>
</body>
</html>
""")
    return notes


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--range", metavar="S001-S030", help="조립할 샷의 처음과 끝을 모두 포함")
    parser.add_argument("--render", action="store_true", help="조립 뒤 HyperFrames MP4 렌더")
    parser.add_argument("--intro-sounds", type=Path, help="공용 인사 음원 sound_raw 경로")
    parser.add_argument("--workers", type=int, default=4, help="HyperFrames 렌더 프로세스 수")
    args = parser.parse_args()
    shots, voice = source_shots()
    ids = [shot["id"] for shot in shots]
    first, last = ids[0], ids[-1]
    if args.range:
        matched = re.fullmatch(r"(S\d{3})-(S\d{3})", args.range.upper())
        if not matched or any(sid not in ids for sid in matched.groups()) or matched[1] > matched[2]:
            parser.error("--range는 S001-S097 안에서 앞 샷-뒤 샷 형식으로 지정합니다.")
        first, last = matched.groups()
    sequence = f"{first}-{last}"
    out = HERE.parent / "test" / sequence if args.range else HERE
    (out / "compositions").mkdir(parents=True, exist_ok=True)
    intro_config = as_json(EP / "intro.json")
    # 공용 인사 상수는 읽기만 해서 전체 편의 타임테이블에도 사용한다.
    intro_source = runpy.run_path(str(INTRO))
    intro = dict(duration=intro_source["DUR"], fade_out=intro_source["FADE_OUT"],
                 voice=dict(line1=intro_source["V1"], line2=intro_source["V2"]))
    selected_shots = shots[ids.index(first):ids.index(last) + 1]
    selected = [shot["id"] for shot in selected_shots]
    if set(selected) & set(INTRO_SHOTS):
        intro = shared_intro(out, intro_config, args.intro_sounds)
    timing, scenes = timetable(shots, voice, intro)
    prepare_pictures(out, selected_shots, timing)
    start, stop = timing[first]["start"], timing[last]["end"]
    captions = captions_for(shots, timing, voice)

    def cue(sid, word):
        return word_time(sid, word, timing, voice, captions)

    notes = index_html(out, selected_shots, timing, start, stop, captions, intro, cue)
    audio = mix(out, timing, scenes, selected, intro_config, start, stop, cue)
    relative = {sid: dict(timing[sid], start=timing[sid]["start"] - start,
                          end=timing[sid]["end"] - start, vstart=timing[sid]["vstart"] - start)
                for sid in selected}
    meta = dict(range=sequence, total=round(stop - start, 6), episode_total=round(timing[ids[-1]]["end"], 6),
                shots=relative, episode_shots=timing, scenes=scenes, notes=notes, audio=audio,
                captions=[dict(cap, start=max(start, cap["start"]) - start, end=min(stop, cap["end"]) - start)
                          for cap in captions if start < cap["end"] and cap["start"] < stop])
    write(out / "timing.json", json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    print(f"{sequence}: {meta['total']:.3f}초 / 97샷 전체 {meta['episode_total']:.3f}초", flush=True)
    print(f"믹스 {audio['i']:.2f} LUFS / {audio['tp']:.2f} dBTP", flush=True)
    if args.render:
        target = out.parent / f"night_{sequence}.mp4" if args.range else out / "renders/night_full.mp4"
        target.parent.mkdir(exist_ok=True)
        command("hyperframes", "render", out, "--output", target, "--fps", FPS, "--workers", args.workers,
                "--strict", "--no-best-effort", "--skill=hyperframes")
        integrated, peak = measure(target)
        # AAC 변환 뒤 피크가 한도를 넘는 경우 영상은 복사하고 WAV만 여유를 두어 다시 인코딩한다.
        if peak >= MASTER_TP:
            corrected = target.with_suffix(".level.mp4")
            gain = MASTER_I - integrated
            ceiling = 10 ** ((MASTER_TP - max(.7, peak - MASTER_TP + .5)) / 20)
            command("ffmpeg", "-v", "error", "-y", "-i", target, "-i", out / "assets/audio/mix.wav",
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k",
                    "-af", f"volume={gain:.3f}dB,alimiter=limit={ceiling:.6f}:level=0:latency=1",
                    "-movflags", "+faststart", corrected)
            corrected.replace(target)
            integrated, peak = measure(target)
        if not args.range:
            target = target.replace(out.parent / target.name)
        print(f"{target}\nMP4 {integrated:.2f} LUFS / {peak:.2f} dBTP")


if __name__ == "__main__":
    main()




