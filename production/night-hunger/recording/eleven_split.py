# 먹는마음 2편에서 고른 일레븐랩스 내레이션(clean/sec_XX_tN.wav)을 sections/sec_XX.wav로 복사해 샷 단위로 자른다(2026-12-11 합의).
# 받아쓰기 단어 시간과 대본 글자를 맞춰(받아쓰기가 숫자로 적은 곳은 한글로 읽어 비교) 샷 경계를 찾고,
# 경계의 앞 단어 끝과 다음 단어 시작 사이에서 무음이 가장 길게 이어지는 곳의 가운데를 자른다. 무음이 없으면 50ms 평균이 가장 조용한 곳에서 자른다.
# 샷마다 앞뒤 무음은 0.05초만 남기고, 구간 안에서의 시작·끝과 앞 샷과의 쉼을 shots.json에 적는다(조립할 때 쉼 길이를 정하는 데 씀).
# 실행(저장소 루트): .venv/bin/python -I production/night-hunger/recording/eleven_split.py [--picks sec_01=1,sec_02=2]
# 지정하지 않은 구간에는 1벌을 쓴다.
import argparse, difflib, json, os, re, shutil
import numpy as np, soundfile as sf
from mlx_audio.stt.utils import load_model

G = os.path.dirname(os.path.abspath(__file__))
AUDIO = f"{G}/out/elevenlabs"
CLEAN, SEC_DIR, OUT = f"{AUDIO}/clean", f"{AUDIO}/sections", f"{AUDIO}/shots"
SHOTS = os.path.join(G, "..", "storyboard", "review", "shots.json")
FILES = ["01", "02", "03", "03", "03", "04", "04", "05", "05", "06", "07", "07", "08", "09", "09"]

parser = argparse.ArgumentParser(description="고른 벌을 구간별로 복사하고 샷으로 자릅니다.")
parser.add_argument("--picks", metavar="SEC=TAKE,...", help="예: sec_01=1,sec_02=2 (기본값: 모든 구간 1벌)")
args = parser.parse_args()
sections = dict.fromkeys((f"sec_{f}" for f in FILES), "1")
picks = {}
if args.picks is not None:
    for pick in args.picks.split(","):
        section, _, take = pick.partition("=")
        if section not in sections or take not in {"1", "2", "3", "4"} or section in picks:
            parser.error(f"잘못되거나 중복된 선택: {pick!r}")
        picks[section] = take
sections.update(picks)

sources = {section: f"{CLEAN}/{section}_t{take}.wav" for section, take in sections.items()}
for source in sources.values():
    if not os.path.isfile(source):
        parser.error(f"음성 파일 없음: {source}")
os.makedirs(SEC_DIR, exist_ok=True)
os.makedirs(OUT, exist_ok=True)
for section, source in sources.items():
    shutil.copyfile(source, f"{SEC_DIR}/{section}.wav")

DIG, UNIT = "영일이삼사오육칠팔구", ["", "십", "백", "천"]
def num_ko(n):
    """정수를 한자어 수 읽기로(예: 2005 → 이천오, 464 → 사백육십사)."""
    if n == 0: return "영"
    out, s = "", str(n)
    if len(s) > 4: return num_ko(int(s[:-4])) + "만" + (num_ko(int(s[-4:])) if int(s[-4:]) else "")
    for i, ch in enumerate(s):
        d, u = int(ch), len(s) - 1 - i
        if d == 0: continue
        out += ("" if d == 1 and u > 0 else DIG[d]) + UNIT[u]
    return out
def hangul(word):
    w = re.sub(r"\d+", lambda m: num_ko(int(m.group())), word).replace("%", "퍼센트")
    return re.sub(r"[^가-힣]", "", w)

asr = load_model("mlx-community/whisper-large-v3-turbo-asr-fp16")
data = json.load(open(SHOTS))
groups = {}
for sec, f in zip(data["sections"], FILES):
    groups.setdefault(f, []).extend(s for sc in sec["scenes"] for s in sc["shots"])

def quiet_cut(y, sr, lo, hi):
    """lo~hi(초)에서 자를 곳: 무음이 가장 길게 이어지는 곳의 가운데, 없으면 가장 조용한 50ms."""
    a, b = max(0, int(lo * sr)), min(len(y), int(hi * sr))
    seg = np.abs(y[a:b]) < 1e-4
    best, i = (0, 0), 0
    while i < len(seg):
        if seg[i]:
            j = i
            while j < len(seg) and seg[j]: j += 1
            if j - i > best[1] - best[0]: best = (i, j)
            i = j
        else: i += 1
    if best[1] - best[0] > int(sr * 0.05): return (a + (best[0] + best[1]) // 2) / sr
    hop = int(sr * 0.01)
    db = np.array([20 * np.log10(np.sqrt(np.mean(y[j:j + hop] ** 2)) + 1e-9) for j in range(a, b - hop, hop)])
    sm = np.convolve(db, np.ones(5) / 5, mode="same")
    return (a + int(np.argmin(sm)) * hop) / sr

def speech_span(y, sr, a, b):
    """a~b(샘플) 안에서 소리가 있는 곳(-50dBFS 넘는 곳)의 앞뒤를 0.05초 여유로."""
    nz = np.nonzero(np.abs(y[a:b]) > 10 ** (-50 / 20))[0]
    if len(nz) == 0: return a, a
    m = int(sr * 0.05)
    return max(a, a + nz[0] - m), min(b, a + nz[-1] + m)

timing, report = {}, []
for f, shots in groups.items():
    path = f"{SEC_DIR}/sec_{f}.wav"
    y, sr = sf.read(path, dtype="float32")
    words = [w for s in asr.generate(path, language="ko", word_timestamps=True).segments for w in s.get("words", [])]
    hyp, owner = "", []  # 받아쓰기 글자열과 글자마다의 단어 번호
    for k, w in enumerate(words):
        h = hangul(w["word"]); hyp += h; owner += [k] * len(h)
    texts = [s for s in shots if s["text"].strip()]
    ref, bounds = "", []
    for s in texts:
        bounds.append(len(ref)); ref += re.sub(r"[^가-힣]", "", s["text"])
    sm = difflib.SequenceMatcher(None, ref, hyp, autojunk=False)
    def map_idx(i):
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if i1 <= i < i2 or (i == i2 and op == "equal" and i2 == len(ref)):
                return j1 + (i - i1 if op == "equal" else round((i - i1) * (j2 - j1) / max(1, i2 - i1)))
        return len(hyp)
    cuts = [0.0]
    for b in bounds[1:]:
        j = min(map_idx(b), len(owner) - 1)
        k = owner[j]
        # 앞 단어 끝 0.12초 앞 ~ 다음 단어 시작 0.3초 뒤에서만 찾는다(쉼표 뒤 쉼이 짧을 때 앞 단어 안을 자르지 않게. 2026-11-27 S038 "따라")
        lo = words[k - 1]["end"] - 0.12 if k > 0 else words[k]["start"] - 0.4
        cuts.append(quiet_cut(y, sr, lo, max(lo + 0.1, words[k]["start"] + 0.3)))
    cuts.append(len(y) / sr)
    prev_end = None
    for s, c0, c1 in zip(texts, cuts, cuts[1:]):
        a, b = speech_span(y, sr, int(c0 * sr), int(c1 * sr))
        clip = y[a:b].copy(); k = int(sr * 0.01)
        if len(clip) > 2 * k: clip[:k] *= np.linspace(0, 1, k); clip[-k:] *= np.linspace(1, 0, k)
        sf.write(f"{OUT}/{s['id']}.wav", clip, sr)
        timing[s["id"]] = {"section": f, "start": round(a / sr, 3), "end": round(b / sr, 3), "dur": round((b - a) / sr, 3),
                           "pause_before": None if prev_end is None else round(a / sr - prev_end, 3), "text": s["text"]}
        prev_end = b / sr
    report.append(f"{f}: 샷 {len(texts)}개, 대본·받아쓰기 일치 {sm.ratio():.3f}")
json.dump(timing, open(f"{OUT}/shots.json", "w"), ensure_ascii=False, indent=1)
print("\n".join(report))
print(f"샷 {len(timing)}개, 말소리 합계 {sum(v['dur'] for v in timing.values()):.1f}초")
