# 수프·팝콘 편 본편(119샷)을 HyperFrames 장면으로 만든다(2026-12-01 합의). 1분 시험(export/test_1min/build.py)을 본편으로 넓힌 것.
# 샷 길이 = 내레이션 + 뒤 쉼(일레븐랩스가 읽은 쉼, 구간이 바뀌면 1초 더), 움직임·전환·소리 = 샷 리스트(shots.json)의 칸.
# 자막은 1분 시험 규칙에 숫자만 실제 표기로 바꾼다. 모션그래픽 세 곳(S026·S034·S036)은 종이·먹선·주홍 한 색.
# 2026-12-02 고침: 첫 인사(C12, S013·S014)는 채널 공용 8초 키네틱 인사(production/brand/intro/make_intro.py)로 바꾸고 그동안 자막을 끈다.
# 화면 텍스트 33곳을 더하고, 화면 그래픽 글자는 페이퍼로지(자막만 프리텐다드), 두 줄 자막은 줄 길이를 맞춘다.
# 소리는 이 스크립트가 한 파일(assets/audio/mix.wav)로 섞는다: 내레이션 기준으로 음악 -16dB(마지막 화면 -8dB), 깔리는 효과음 -24dB,
# 한 번 나는 효과음은 순간 최대가 깔린 소리보다 5dB 위. 전체는 -14 LUFS, 순간 최대 -1dBTP.
# 자산(그림·음성·음원·글꼴)은 assets/에 만들고 저장소에는 올리지 않는다(.gitignore).
# 실행: 저장소 맨 위 .venv/bin/python -I build.py   → index.html, compositions/*.html, timing.json, assets/
import glob, html, json, os, re, shutil, subprocess, sys
import numpy as np, soundfile as sf, librosa
from PIL import Image, ImageChops, ImageStat, ImageFont
from scipy.ndimage import gaussian_filter, label
from scipy.signal import lfilter

HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.dirname(os.path.dirname(HERE))               # production/soup-popcorn
REPO = os.path.dirname(os.path.dirname(EP))
GEN = f"{EP}/shotlist/gen"
VDIR = f"{EP}/recording/out/elevenlabs/shots"
SFXD = f"{EP}/recording/out/elevenlabs/sfx/raw"
SUNO = f"{EP}/recording/out/suno"
BAG = glob.glob(f"{EP}/recording/sounds/bag_b_*.mp3")[0]
PAPER = f"{REPO}/production/style/refs/paper.png"
FONTS = ["Pretendard-Medium.otf", "Paperlogy-8ExtraBold.ttf", "Paperlogy-5Medium.ttf"]   # 자막은 프리텐다드, 화면 그래픽은 페이퍼로지
INTRO_PY = f"{REPO}/production/brand/intro/make_intro.py"
A = f"{HERE}/assets"
SR = 48000

# ── 시간 규칙(2026-12-01 합의) ──
LEAD = 1.0          # S001 앞 1초: 검은 화면에서 밝아짐
SEC_GAP = 1.0       # 구간이 바뀌면 1초 더 쉼
CROSS = 0.4         # 다른 구간 파일로 넘어갈 때의 기본 쉼(일레븐랩스가 읽은 쉼이 없는 곳)
DISSOLVE = 0.6
SILENT = {"S004": 2.0}                                   # 읽지 않는 샷: 봉지 바스락 뒤 정적
EXTRA = {"S012": 1.0, "S111": 1.0, "S101": 1.5, "S103": 1.0}  # 대본의 [한 박자 쉼] 두 곳, 샷 리스트의 '문장 뒤 정적 1.5초'·'1초 더 유지'
BLACK = {"S098": 0.4}                                    # '검은 화면 짧게 뒤 바로 컷'
LAST, END_HOLD, FADE_END = "S119", 10.0, 0.8              # 마지막 화면 10초 뒤 0.8초에 걸쳐 어두워짐
MG = {"S013", "S014", "S026", "S034", "S036"}               # S013·S014는 첫 인사(intro.html)가 덮는다
INK, VERM = "#151413", "#D2452B"                         # 중성 검정 먹선, 주홍(그림체 가이드)

# ── 소리 규칙 ──
REL_MUSIC, REL_END = -16.0, -8.0      # 내레이션 대비: 음악(-32 LUFS 상당), 마지막 화면의 음악(-24 LUFS 상당)
REL_AMB, REL_AMB_LOW = -24.0, -30.0   # 깔리는 효과음(-40 상당), '아주 작게'(-46 상당)
SFX_OVER = 5.0                        # 한 번 나는 소리: 순간 최대가 깔린 소리보다 5dB 위
MASTER_I, MASTER_TP = -14.0, -1.0
C_CHANGE = 63.0                       # C곡에서 결이 바뀌는 곳(분석: 60~64초 사이 음색이 밝아짐). 맞추는 방식은 C_MODE
C_MODE = "start"                      # "start": C48에서 곡 처음부터 / "align": 결 바뀜을 C54에 맞춤(사용자 확인 뒤 정함)

# 자막에서 실제 표기로 바꾸는 숫자(대본은 한글로 읽는 표기)
NUMS = [("이천이십사 년", "2024년"), ("이천십일 년", "2011년"), ("이천오 년", "2005년"), ("천구백오륙십 년대", "1950~60년대"),
        ("칠십삼 퍼센트", "73%"), ("삼십이 퍼센트", "32%"), ("사백육십사 명", "464명"), ("십오 분에서 이십 분쯤", "15분에서 20분쯤"),
        ("이십 분 동안", "20분 동안"), ("꼬박 이 주가", "꼬박 2주가"), ("튀긴 지 이 주 된", "튀긴 지 2주 된")]

for d in ("img", "fonts", "audio"): os.makedirs(f"{A}/{d}", exist_ok=True)
os.makedirs(f"{HERE}/compositions", exist_ok=True)
for f in FONTS: shutil.copy2(os.path.expanduser(f"~/Library/Fonts/{f}"), f"{A}/fonts/{f}")

# 첫 인사: 공용 스크립트가 compositions/intro.html, assets/intro/(그림·글꼴·곡과 효과음 intro_fx.wav)를 만든다
subprocess.run([sys.executable, "-I", INTRO_PY, f"{EP}/intro.json", "--out", HERE], check=True, capture_output=True)
INTRO = json.load(open(f"{A}/intro/intro.json"))
INTRO_SHOTS = ("S013", "S014")

# ── 1) 샷 순서와 시간 ──
data = json.load(open(f"{EP}/storyboard/review/shots.json"))
SECS = [[s for sc in sec["scenes"] for s in sc["shots"]] for sec in data["sections"]]
ORDER = [s for sh in SECS for s in sh]
SECOF = {s["id"]: k for k, sh in enumerate(SECS) for s in sh}
VT = json.load(open(f"{VDIR}/shots.json"))
assert all(s["id"] in VT for s in ORDER if s["text"].strip()), "내레이션이 없는 샷이 있음"

def pause_after(i):
    sid = ORDER[i]["id"]
    nxt = next((s["id"] for s in ORDER[i + 1:] if s["id"] in VT), None)
    p = CROSS
    if nxt and VT[nxt]["section"] == VT[sid]["section"] and VT[nxt]["pause_before"] is not None: p = VT[nxt]["pause_before"]
    if i + 1 < len(ORDER) and SECOF[ORDER[i + 1]["id"]] != SECOF[sid]: p += SEC_GAP
    return p + EXTRA.get(sid, 0.0)

T, t = {}, 0.0
for i, s in enumerate(ORDER):
    sid = s["id"]
    if sid in SILENT: T[sid] = dict(start=t, dur=SILENT[sid], vstart=None, vdur=0.0)
    elif sid == LAST: T[sid] = dict(start=t, dur=END_HOLD + FADE_END, vstart=None, vdur=0.0)
    elif sid == "S013":   # 첫 인사 8초: 줄 1은 0.85초, 줄 2는 4.40초에. 끝 0.4초는 다음 샷과 겹쳐 디졸브
        T[sid] = dict(start=t, dur=INTRO["voice"]["line2"], vstart=t + INTRO["voice"]["line1"], vdur=VT[sid]["dur"])
    elif sid == "S014":
        T[sid] = dict(start=t, dur=INTRO["duration"] - INTRO["voice"]["line2"] - INTRO["fade_out"], vstart=t, vdur=VT[sid]["dur"])
    else:
        lead = LEAD if i == 0 else BLACK.get(sid, 0.0)
        T[sid] = dict(start=t, dur=lead + VT[sid]["dur"] + pause_after(i), vstart=t + lead, vdur=VT[sid]["dur"])
    t += T[sid]["dur"]
TOTAL = round(t, 3)
SCENE = {}
for s in ORDER:
    a, b = T[s["id"]]["start"], T[s["id"]]["start"] + T[s["id"]]["dur"]
    SCENE.setdefault(s["scene"], [a, b])[1] = b
S0 = lambda c: SCENE[c][0]
S1 = lambda c: SCENE[c][1]

def motion(s):
    m = s["motion"]
    if s["id"] in MG: return ("mg", 0)
    if "뒤로 빼기" in m: return ("pull", 1.05)
    if "패닝" in m and "아래에서 위로" in m: return ("tilt", -0.02)
    if "패닝" in m and "아래쪽으로" in m: return ("tilt", 0.02)
    if "패닝" in m: return ("pan", 0.02)
    if "아주 느린 밀기" in m: return ("push", 1.02)
    if "밀기" in m: return ("push", 1.035)
    if "정지에 가까움" in m: return ("push", 1.012)
    return ("still", 0)
dissolve = lambda s: "디졸브" in s["motion"]

# ── 2) 그림 ──
def paper_overlay(img, strength=2.0):  # tools/paper_overlay.py와 같은 방식
    g = Image.open(PAPER).convert("L").resize(img.size, Image.LANCZOS)
    mean = ImageStat.Stat(g).mean[0]
    tex = g.point(lambda v: max(0, min(255, round(128 + strength * 4 * (v - mean)))))
    return ImageChops.soft_light(img, Image.merge("RGB", (tex, tex, tex)))

def fresh(dst, *srcs): return not os.path.exists(dst) or any(os.path.getmtime(dst) < os.path.getmtime(s) for s in srcs)

for s in ORDER:
    sid = s["id"]; src = f"{GEN}/{sid}_paper.png"; dst = f"{A}/img/{sid}.jpg"
    if sid in {"S026", "S034", "S036"}: continue     # 막대·숫자 모션그래픽은 그림을 쓰지 않는다(S034는 아래에서 합성)
    if fresh(dst, src): Image.open(src).convert("RGB").resize((1920, 1080), Image.LANCZOS).save(dst, quality=92)

def cutout(im, box):
    """종이 바탕에서 그림 부분만 떼어 낸다: 바탕색과 비슷하고 가장자리에 이어진 곳을 투명하게."""
    c = np.asarray(im.crop(box).convert("RGB")).astype(float)
    bgc = np.median(np.concatenate([c[:4].reshape(-1, 3), c[-4:].reshape(-1, 3), c[:, :4].reshape(-1, 3), c[:, -4:].reshape(-1, 3)]), 0)
    near = np.linalg.norm(c - bgc, axis=2) < 34
    lab, _ = label(near)
    edge = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(edge))
    alpha = gaussian_filter((~bg).astype(float), 0.8)
    return Image.fromarray(np.dstack([c, alpha * 255]).astype(np.uint8), "RGBA")

ref26 = Image.open(f"{GEN}/S026_paper.png").convert("RGB")
bgc = np.median(np.asarray(ref26.crop((1100, 40, 1500, 300))).reshape(-1, 3), 0)
if fresh(f"{A}/img/mg_paper.jpg", f"{GEN}/S026_paper.png", PAPER):
    paper_overlay(Image.new("RGB", (1536, 864), tuple(int(v) for v in bgc))).resize((1920, 1080), Image.LANCZOS).save(f"{A}/img/mg_paper.jpg", quality=92)
    for name, box in (("bowl_plain", (196, 246, 344, 341)), ("bowl_funnel", (436, 96, 594, 217))):
        b = cutout(ref26, box); b.resize((round(b.width * 1.25), round(b.height * 1.25)), Image.LANCZOS).save(f"{A}/img/{name}.png")
BOWL = {k: Image.open(f"{A}/img/{k}.png").size for k in ("bowl_plain", "bowl_funnel")}
if fresh(f"{A}/img/mg_464.jpg", f"{GEN}/S034_paper.png", PAPER):
    ref34 = Image.open(f"{GEN}/S034_paper.png").convert("RGB")
    grid = cutout(ref34, (100, 50, 1440, 610))
    canvas = Image.open(f"{A}/img/mg_paper.jpg").convert("RGB")
    sc = min(1500 / grid.width, 520 / grid.height)
    grid = grid.resize((round(grid.width * sc), round(grid.height * sc)), Image.LANCZOS)
    canvas.paste(grid, ((1920 - grid.width) // 2, 345), grid)
    canvas.save(f"{A}/img/mg_464.jpg", quality=92)

# ── 3) 자막 ──
def speech_runs(y, sr):
    hop = int(sr * 0.01); db = np.array([20 * np.log10(np.sqrt(np.mean(y[i:i + hop] ** 2)) + 1e-9) for i in range(0, len(y) - hop, hop)])
    on = db > -45; runs, i = [], 0
    while i < len(on):
        if on[i]:
            j = i
            while j < len(on) and (on[j] or on[j:j + 25].any()): j += 1
            runs.append([i * 0.01, j * 0.01]); i = j
        else: i += 1
    return runs

syl = lambda s: max(1, len(re.findall(r"[가-힣]", s)))
def chunks(text):
    """문장 끝에서는 늘 나누고, 쉼표에서는 앞뒤가 모두 9음절 이상일 때만 나눈다(1분 시험 규칙)."""
    out = []
    for sent in [p.strip() for p in re.split(r"(?<=[.?!])\s+", text) if p.strip()]:
        parts = [p.strip() for p in re.split(r"(?<=,)\s+", sent) if p.strip()]
        merged = [parts[0]]
        for p in parts[1:]:
            if syl(merged[-1]) >= 9 and syl(p) >= 9: merged.append(p)
            else: merged[-1] = merged[-1] + " " + p
        out += merged
    return [re.sub(r"[.,]$", "", p) for p in out]
def notation(p):
    for a, b in NUMS: p = p.replace(a, b)
    return p

CAPS, REPLACED = [], []
for s in ORDER:
    sid = s["id"]
    if T[sid]["vstart"] is None or sid in INTRO_SHOTS: continue     # 첫 인사 동안은 자막을 끈다(화면 글자가 같은 말)
    y, sr = sf.read(f"{VDIR}/{sid}.wav", dtype="float32")
    runs, parts = speech_runs(y, sr), chunks(s["text"])
    a0, a1 = runs[0][0], runs[-1][1]
    w = np.cumsum([0] + [syl(p) for p in parts])
    for k, p in enumerate(parts):
        st = a0 + (a1 - a0) * w[k] / w[-1]; en = a0 + (a1 - a0) * w[k + 1] / w[-1]
        for r0, r1 in zip(runs, runs[1:]):
            mid = (r0[1] + r1[0]) / 2
            if abs(mid - en) < 0.6 and k < len(parts) - 1: en = r0[1]
            if abs(mid - st) < 0.6 and k > 0: st = r1[0]
        shown = notation(p)
        if shown != p: REPLACED.append((sid, p, shown))
        CAPS.append({"shot": sid, "text": shown, "start": round(T[sid]["vstart"] + st - 0.08, 3), "end": round(T[sid]["vstart"] + en + 0.25, 3)})
for a, b in zip(CAPS, CAPS[1:]):
    if a["end"] > b["start"] - 0.02: a["end"] = round(b["start"] - 0.02, 3)

# ── 4) 소리 섞기 ──
def kfilter(x):
    x = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585], x, axis=0)
    return lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621], x, axis=0)
def blocks(x):
    z = (kfilter(x.astype(np.float64)) ** 2).sum(1); c = np.concatenate([[0], np.cumsum(z)]); w, h = int(0.4 * SR), int(0.1 * SR)
    if len(z) < w: return np.array([c[-1] / max(1, len(z))])
    idx = np.arange(0, len(z) - w + 1, h); return (c[idx + w] - c[idx]) / w
def lufs(x):  # BS.1770 통합 음량(절대 -70, 상대 -10 게이트)
    p = blocks(x); L = -0.691 + 10 * np.log10(p + 1e-15); p = p[L > -70]
    if len(p) == 0: return -70.0
    rel = -0.691 + 10 * np.log10(p.mean()) - 10
    return -0.691 + 10 * np.log10(p[-0.691 + 10 * np.log10(p) > rel].mean())
def mmax(x): return -0.691 + 10 * np.log10(blocks(x).max() + 1e-15)

def load(path):
    y, _ = librosa.load(path, sr=SR, mono=False)
    y = np.atleast_2d(y).T
    return np.repeat(y, 2, 1) if y.shape[1] == 1 else y[:, :2]

N = int((TOTAL + 0.5) * SR)
VOX, MUS, FX = (np.zeros((N, 2), np.float32) for _ in range(3))
for s in ORDER:
    if T[s["id"]]["vstart"] is None: continue
    y, _ = sf.read(f"{VDIR}/{s['id']}.wav", dtype="float32")
    n0 = int(T[s["id"]]["vstart"] * SR); VOX[n0:n0 + len(y)] += y[:, None]
NARR = lufs(VOX)   # 스테레오로 놓인 내레이션의 음량이 모든 크기의 기준

def ramp(n, fin, fout):
    e = np.ones(n, np.float32); a, b = int(fin * SR), int(fout * SR)
    if a: e[:min(a, n)] *= np.linspace(0, 1, min(a, n))
    if b: e[-min(b, n):] *= np.linspace(1, 0, min(b, n))
    return e

def put(buf, seg, t0, gain, fin, fout, keys=None):
    n0 = int(t0 * SR); n = min(len(seg), N - n0)
    e = ramp(n, fin, fout) * gain
    if keys:
        kt, kv = zip(*sorted(keys)); e *= np.interp(t0 + np.arange(n) / SR, kt, kv).astype(np.float32)
    buf[n0:n0 + n] += seg[:n] * e[:, None]

MUSIC_FILES = json.load(open(f"{SUNO}/clips.json"))["final_files"]
TRK = {k: load(f"{SUNO}/{v}") for k, v in MUSIC_FILES.items()}
SPANS = []  # 음악이 깔리는 시간(효과음의 기준 크기를 정할 때 씀)
def music(key, t0, t1, media0, keys=None, fin=1.8, fout=1.8, rel=REL_MUSIC, tail_rel=None):
    x = TRK[key]; m0 = int(media0 * SR); seg = x[m0:m0 + int((t1 - t0) * SR)]
    g = 10 ** ((NARR + rel - lufs(seg)) / 20)
    put(MUS, seg, t0, g, fin, fout, keys); SPANS.append((t0, t0 + len(seg) / SR))
    return g, len(seg) / SR

X = 0.6  # 곡이 바뀌는 곳의 겹침
A_STOP = S0("C12") + 0.2                                                      # 첫 인사 앞에서 잦아들고
music("A", S0("C09"), A_STOP, 0.0, fout=1.5)
music("A", S0("C13"), S1("C13") + X, A_STOP - S0("C09"), fin=1.5)            # C13에서 멈췄던 자리부터 다시
ifx = load(f"{A}/intro/intro_fx.wav")                                         # 첫 인사의 곡·효과음(목소리와의 크기 관계는 미리보기 그대로)
put(MUS, ifx, T["S013"]["start"], 1.0, 0.0, 0.0); SPANS.append((T["S013"]["start"], T["S013"]["start"] + len(ifx) / SR))
bkeys = [(S0("C23"), 1), (S0("C23") + 0.6, 0.02), (S0("C24"), 0.02), (S0("C24") + 0.8, 0.4), (S0("C25"), 0.4), (S0("C25") + 1.0, 1),
         (S0("C37"), 1), (S1("C37"), 0.0)]                                     # C23 멈춤, C24 낮게, C25 다시, C37 잦아듦
music("B", S0("C14") - X, S1("C37"), 0.0, bkeys, fout=0.3)
lenB = len(TRK["B"]) / SR; d46 = S1("C46") - S0("C46") + 1.0
music("B", S0("C46") - 0.5, S1("C46") + 0.5, lenB - d46 - 0.2)                  # C46: B의 끝부분
music("A", S0("C47") - 0.3, S1("C47") + X, 0.0, fin=1.2, fout=1.2)           # C47: A의 일부(같은 낮은 음)
c_media = max(0.0, C_CHANGE - (S0("C54") - S0("C48"))) if C_MODE == "align" else 0.0
ckeys = [(S0("C63"), 1), (S0("C63") + 0.3, 0.02), (S0("C63") + 1.1, 0.02), (S0("C63") + 1.6, 1), (S0("C64"), 1), (S1("C64"), 0.0)]  # C63 한 박자 멈춤, C64 잦아듦
_, lenC = music("C", S0("C48"), S1("C64"), c_media, ckeys, fout=0.3)
dkeys = [(S0("C78"), 1), (S0("C78") + 1.5, 0.5), (S0("C79"), 0.5), (S1("C79"), 0.0)]  # C78 가늘어짐, C79 잦아듦
music("D", S0("C65"), S1("C79"), 0.0, dkeys, fout=0.3)
lenE = len(TRK["E"]) / SR; spanE = TOTAL - S0("C88")
e0 = max(0.0, lenE - spanE - 0.3)                                              # 곡의 끝(마지막 화음)을 영상 끝에 맞춘다
segE = TRK["E"][int(e0 * SR):int((e0 + spanE) * SR)]
gE = 10 ** ((NARR + REL_MUSIC - lufs(segE)) / 20)
endseg = TRK["E"][int((e0 + T[LAST]["start"] - S0("C88")) * SR):int((e0 + spanE) * SR)]
up = 10 ** ((NARR + REL_END - lufs(endseg)) / 20) / gE                           # 마지막 화면: 내레이션보다 8dB 아래까지 올림
ekeys = [(S0("C91"), 1), (S1("C91"), 0.35), (S0("C92"), 0.35), (S0("C92") + 2.0, 1),   # C91 잦아든 뒤 C92에서 다시
         (T[LAST]["start"] - 0.5, 1), (T[LAST]["start"] + 1.5, up)]
put(MUS, segE, S0("C88"), gE, 1.8, FADE_END, ekeys); SPANS.append((S0("C88"), TOTAL))
in_music = lambda t: any(a <= t < b for a, b in SPANS)

SFX = {os.path.basename(p)[:-4]: load(p) for p in glob.glob(f"{SFXD}/*.mp3")}
SFX["bag_b"] = load(BAG)
def tile(x, n):
    xf = int(0.05 * SR); out = x.copy()
    while len(out) < n:
        f = np.linspace(0, 1, xf, dtype=np.float32)[:, None]
        out = np.concatenate([out[:-xf], out[-xf:] * (1 - f) + x[:xf] * f, x[xf:]])
    return out[:n]
def amb(key, t0, t1, rel=REL_AMB, keys=None, fin=0.8, fout=0.8):
    x = SFX[key]; g = 10 ** ((NARR + rel - lufs(x)) / 20)
    put(FX, tile(x, int((t1 - t0) * SR)), t0, g, fin, fout, keys)
def one(key, t0, m0=0.0, m1=None, fout=0.05, over=SFX_OVER, bed=None):
    x = SFX[key]; seg = x[int(m0 * SR):int(m1 * SR) if m1 else len(x)]
    bed = bed if bed is not None else (REL_MUSIC if in_music(t0) else REL_AMB)
    g = 10 ** ((NARR + bed + over - mmax(seg)) / 20)
    put(FX, seg, t0, g, 0.01, fout)

# 깔리는 소리(콘티 소리 칸)
amb("sfx01_projector", 0.0, S1("C08") + 0.4, keys=[(S0("C04") + 0.6, 1), (S0("C04") + 0.9, 0.15), (S1("C04") - 0.2, 0.15), (S1("C04"), 1)], fin=1.0)
amb("sfx06_lobby", S0("C05"), S1("C08") + 0.4)
amb("sfx08_simmer", S0("C16"), S1("C16"))
amb("sfx13_clock", S0("C20"), S1("C20"), REL_AMB_LOW)
amb("sfx01_projector", S0("C32"), S1("C35"))
amb("sfx06_lobby", S0("C32"), S1("C35"), REL_AMB - 4)
amb("sfx16_movie", S0("C34"), S1("C34"))
amb("sfx02_old_projector", S0("C38"), S1("C38") + 0.8, REL_AMB_LOW)
amb("sfx07_old_lobby", S0("C39"), S1("C45"), keys=[(S0("C45"), 1), (S0("C45") + 1.5, 1.8)])   # C45 웅성임이 커짐
amb("sfx06_lobby", S0("C45"), S1("C45"), REL_AMB + 2, fin=1.5)
amb("sfx16_movie", S0("C61"), S1("C61"))                                                     # 예고편 소리 낮게
amb("sfx17_room_tone", S0("C62"), S1("C62"), fin=0.05)                                       # 영화관 소리가 끊기고 조용한 방
amb("sfx20_grill", S0("C69"), S1("C71"))
amb("sfx18_home_life", S0("C74"), S1("C75"), REL_AMB - 2)
amb("sfx01_projector", S0("C80"), S1("C82"), fout=0.3)                                       # C83 정적
amb("sfx16_movie", S0("C84"), S1("C87"), keys=[(S0("C86"), 1), (S0("C86") + 1.0, 1.6), (S0("C87"), 1.6), (S0("C87") + 1.0, 0.7)])
amb("sfx19_birds", S0("C92"), S1("C92") + 1.0, REL_AMB_LOW, fin=1.5, fout=1.5)
# 한 번 나는 소리
one("sfx03_paper_tub", S0("C03") + 0.3)
one("sfx03_paper_tub", S0("C04"), fout=0.15, bed=REL_AMB)
one("sfx09_spoon", S0("C17") + 0.3, 0.0, 2.2, fout=0.2)
one("sfx10_ladle_pour", S0("C19") + 0.3)
for k, off in enumerate([0.2, 0.9, 1.5, 2.6, 3.3]):                                         # C28 숟가락 소리 여럿(겹쳐 씀)
    one("sfx09_spoon", S0("C28") + off, 0.3 * k, 0.3 * k + 1.4, fout=0.2, over=SFX_OVER - 2 * (k % 2))
one("sfx03_paper_tub", S0("C33") + 0.3)
one("sfx05_popcorn_grab", S0("C34") + 0.8)
one("sfx14_scale", S0("C35") + 0.4)
one("sfx04_popcorn_pour", S0("C43") + 0.3)
one("sfx15_pencil", S0("C53") + 0.5)
for k in range(int((S1("C60") - S0("C60") - 0.6) / 1.6) + 1):                              # C60 일정한 간격의 바스락
    one("sfx03_paper_tub", S0("C60") + 0.3 + 1.6 * k, 0.0, 1.0, fout=0.15)
one("sfx11_ladle_pot", S0("C66") + 0.4)
one("sfx12_chopsticks", S0("C68") + 0.5)
one("sfx21_meat_on_grill", S0("C70") + 0.3)
one("bag_b", S0("C76") + 0.2, 0.25, 1.20, fout=0.15)                                       # Pixabay 봉지 소리 b
one("sfx22_snack_plate", S0("C77") + 0.4)
one("sfx03_paper_tub", S0("C82") + 0.2, 0.0, 0.6, fout=0.1)                                  # 바스락이 짧게 멈춤
one("sfx09_spoon", S0("C95") + 0.3, max(0.0, len(SFX["sfx09_spoon"]) / SR - 1.6), None, fout=0.2)  # 숟가락 내려놓는 소리(끝부분)

MIX = VOX + MUS + FX
pre = f"{A}/audio/mix_pre.wav"; out = f"{A}/audio/mix.wav"
sf.write(pre, MIX, SR, subtype="FLOAT")
def measure(path):
    s = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    d = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", s).group(0)); return float(d["input_i"]), float(d["input_tp"])
def level(gain):
    lim = 10 ** ((MASTER_TP - 0.5) / 20)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", pre, "-af", f"volume={gain:.2f}dB,alimiter=limit={lim:.4f}:attack=5:release=50:level=disabled",
                    "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", out], check=True)
i0, _ = measure(pre); gain = MASTER_I - i0; level(gain); i1, tp = measure(out)
for _ in range(3):
    if abs(i1 - MASTER_I) <= 0.3: break
    gain += MASTER_I - i1; level(gain); i1, tp = measure(out)
os.remove(pre)

# ── 5) HTML ──
def scene(k, shots):
    first = shots[0]; host0 = T[first["id"]]["start"] - (DISSOLVE if dissolve(first) else 0.0) + BLACK.get(first["id"], 0.0)
    host1 = T[shots[-1]["id"]]["start"] + T[shots[-1]["id"]]["dur"]
    clips, js, lane = [], [], 1
    for z, s in enumerate(shots, 1):
        sid = s["id"]; kind, amt = motion(s)
        if kind == "mg": continue
        st = T[sid]["start"] + BLACK.get(sid, 0.0) - host0; du = T[sid]["dur"] - BLACK.get(sid, 0.0)
        if dissolve(s): st, du = st - DISSOLVE, du + DISSOLVE
        lane = 3 - lane if dissolve(s) else lane
        clips.append(f'    <div id="p-{sid}" class="clip pic" data-start="{st:.3f}" data-duration="{du:.3f}" data-track-index="{lane}" style="z-index:{z}"><img id="img-{sid}" src="assets/img/{sid}.jpg" alt="{sid}"></div>')
        if kind == "push": js.append(f'tl.fromTo("#img-{sid}", {{ scale: 1 }}, {{ scale: {amt}, duration: {du:.3f}, ease: "none" }}, {st:.3f});')
        if kind == "pull": js.append(f'tl.fromTo("#img-{sid}", {{ scale: {amt} }}, {{ scale: 1, duration: {du:.3f}, ease: "none" }}, {st:.3f});')
        if kind == "pan": js.append(f'tl.fromTo("#img-{sid}", {{ scale: {1 + 2 * amt:.3f}, xPercent: {amt * 100:.2f} }}, {{ scale: {1 + 2 * amt:.3f}, xPercent: {-amt * 100:.2f}, duration: {du:.3f}, ease: "none" }}, {st:.3f});')
        if kind == "tilt": js.append(f'tl.fromTo("#img-{sid}", {{ scale: {1 + 2 * abs(amt):.3f}, yPercent: {amt * 100:.2f} }}, {{ scale: {1 + 2 * abs(amt):.3f}, yPercent: {-amt * 100:.2f}, duration: {du:.3f}, ease: "none" }}, {st:.3f});')
        if sid == ORDER[0]["id"]: js.append(f'tl.fromTo("#p-{sid} img", {{ opacity: 0 }}, {{ opacity: 1, duration: {LEAD}, ease: "none" }}, 0);')
        if dissolve(s): js.append(f'tl.fromTo("#img-{sid}", {{ opacity: 0 }}, {{ opacity: 1, duration: {DISSOLVE}, ease: "none" }}, {st:.3f});')
        if sid == LAST: js.append(f'tl.to("#img-{sid}", {{ opacity: 0, duration: {FADE_END}, ease: "none" }}, {st + du - FADE_END - 0.04:.3f});')
        if sid == "S020":  # 관 속 기포가 위로 올라가는 움직임(샷 리스트 움직임 칸)
            bubs = []
            for j in range(9):
                x = 955 + (-6, 4, -2, 7, -5, 2, -7, 5, 0)[j]; sz = (7, 9, 6, 8, 10, 6, 7, 9, 8)[j]
                bubs.append(f'<span id="bub{j}" class="bub" style="left:{x - sz / 2:.0f}px;top:565px;width:{sz}px;height:{sz}px"></span>')
                period = 1.8; reps = int(du / period) + 1
                js.append(f'tl.set("#bub{j}", {{ y: 0, opacity: 0 }}, 0);')
                js.append(f'tl.to("#bub{j}", {{ keyframes: [{{ opacity: 0.95, duration: 0.15 }}, {{ y: -290, duration: {period - 0.3:.2f}, ease: "none" }}, {{ opacity: 0, duration: 0.15 }}], repeat: {reps} }}, {st + 0.2 * j:.3f});')
            clips.append(f'    <div id="fx-{sid}" class="clip fx" data-start="{st:.3f}" data-duration="{du:.3f}" data-track-index="3" style="z-index:{z + 50}">{"".join(bubs)}</div>')
    cid = f"sec{k + 1:02d}"
    body = f"""<template>
  <style>
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    .pic {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; overflow: hidden; }}
    .pic img {{ display: block; width: 1920px; height: 1080px; object-fit: cover; }}
    .fx {{ position: absolute; inset: 0; overflow: hidden; }}
    .bub {{ position: absolute; border-radius: 50%; border: 1.6px solid rgba(255, 241, 226, 0.92); opacity: 0; }}
  </style>
  <div id="root" data-composition-id="{cid}" data-width="1920" data-height="1080">
{chr(10).join(clips)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {(chr(10) + '    ').join(js)}
    window.__timelines["{cid}"] = tl;
  </script>
</template>
"""
    return cid, host0, host1 - host0, body

def stepped(prefix, frames, fmt):
    """숫자가 올라가는 모습: 프레임마다 한 칸씩 보이게(seek해도 같은 화면)."""
    spans, js = [], []
    for j, (tt, v) in enumerate(frames):
        spans.append(f'<span id="{prefix}{j}" class="num">{fmt(v)}</span>')
        js.append(f'tl.set("#{prefix}{j}", {{ opacity: 1 }}, {tt:.3f});')
        if j + 1 < len(frames): js.append(f'tl.set("#{prefix}{j}", {{ opacity: 0 }}, {frames[j + 1][0]:.3f});')
    return "".join(spans), js
def count(v1, t0, dur, v0=0):
    fr = []; n = max(2, int(dur * 30))
    for j in range(n + 1):
        u = j / n; e = 1 - (1 - u) ** 2.2
        v = round(v0 + (v1 - v0) * e)
        if not fr or fr[-1][1] != v: fr.append((t0 + dur * u, v))
    return fr

FONTCSS = """@font-face { font-family: "PB"; src: url('assets/fonts/Paperlogy-8ExtraBold.ttf'); }
    @font-face { font-family: "PM"; src: url('assets/fonts/Paperlogy-5Medium.ttf'); }"""

BASE, UNIT, BW = 770, 220, 180    # 막대 바닥선(y), 일반 그릇 막대 높이, 막대 너비
PAIRS = [dict(x=(400, 660), r=1.73, label="2005 원연구 · +", n=73), dict(x=(1080, 1340), r=1.32, label="2024 독립 재현 · 약 +", n=32)]
def bars_html(pi, grow):
    p = PAIRS[pi]; h = (UNIT, UNIT * p["r"]); parts, ids = [], []
    for j, (x, hh, cls, bowl) in enumerate(zip(p["x"], h, ("plain", "auto"), ("bowl_plain", "bowl_funnel"))):
        bw, bh = BOWL[bowl]; bid = f"b{pi}{j}"
        parts.append(f'<div id="{bid}" class="bar {cls}" style="left:{x}px;top:{BASE - hh:.0f}px;width:{BW}px;height:{hh:.0f}px"></div>')
        parts.append(f'<img id="{bid}w" class="bowl" src="assets/img/{bowl}.png" alt="" style="left:{x + (BW - bw) / 2:.0f}px;top:{BASE - hh - bh + 4:.0f}px;width:{bw}px;height:{bh}px">')
        ids.append((bid, hh))
    top = BASE - UNIT * p["r"] - BOWL["bowl_funnel"][1] - 28
    cx = (p["x"][0] + p["x"][1] + BW) / 2
    return "".join(parts), ids, top, cx

def mg_bars(sid, pairs_static, pair_grow):
    d = T[sid]["dur"]; cid = f"mg-{sid.lower()}"; body, js = [], []
    for pi in pairs_static + [pair_grow]:
        h, ids, top, cx = bars_html(pi, pi == pair_grow); body.append(h)
        p = PAIRS[pi]; fr = count(p["n"], 0.9, 1.4) if pi == pair_grow else [(0.0, p["n"])]
        nums, njs = stepped(f"n{pi}-", fr, str); js += njs
        body.append(f'<div id="lab{pi}" class="lab" style="left:{cx - 400:.0f}px;top:{top - 62:.0f}px"><span>{p["label"]}</span><span class="slot">{nums}</span><span>%</span></div>')
        if pi == pair_grow:
            (b0, h0), (b1, h1) = ids
            js.append(f'tl.fromTo("#{b0}", {{ scaleY: 0 }}, {{ scaleY: 1, duration: 0.6, ease: "power2.out" }}, 0.2);')
            js.append(f'tl.fromTo("#{b0}w", {{ y: {h0:.0f}, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 0.6, ease: "power2.out" }}, 0.2);')
            js.append(f'tl.fromTo("#{b1}", {{ scaleY: 0 }}, {{ scaleY: 1, duration: 1.4, ease: "power2.out" }}, 0.9);')
            js.append(f'tl.fromTo("#{b1}w", {{ y: {h1:.0f}, opacity: 0 }}, {{ y: 0, opacity: 1, duration: 1.4, ease: "power2.out" }}, 0.9);')
            js.append(f'tl.fromTo("#lab{pi}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.3, ease: "none" }}, 0.9);')
    return cid, T[sid]["start"], d, f"""<template>
  <style>
    {FONTCSS}
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    .lay {{ position: absolute; inset: 0; }}
    .lay > img.bg {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; }}
    #ground {{ position: absolute; left: 330px; top: {BASE}px; width: 1260px; height: 3px; background: {INK}; opacity: 0.85; mix-blend-mode: multiply; }}
    .bar {{ position: absolute; transform-origin: 50% 100%; mix-blend-mode: multiply; }}
    .bar.plain {{ background: repeating-linear-gradient(135deg, #2a2826 0 2px, #6a6560 2px 4px); border: 2px solid {INK}; }}
    .bar.auto {{ background: {VERM}; }}
    .bowl {{ position: absolute; }}
    .lab {{ position: absolute; width: 800px; text-align: center; font-family: "PB", sans-serif; font-size: 50px; line-height: 1;
      color: {INK}; white-space: nowrap; mix-blend-mode: multiply; }}
    .slot {{ position: relative; display: inline-block; width: 1.25em; height: 1em; vertical-align: top; font-variant-numeric: tabular-nums; }}
    .num {{ position: absolute; right: 0; top: 0; opacity: 0; }}
  </style>
  <div id="root" data-composition-id="{cid}" data-width="1920" data-height="1080">
    <div id="{cid}-lay" class="clip lay" data-start="0" data-duration="{d:.3f}" data-track-index="1"><img class="bg" src="assets/img/mg_paper.jpg" alt=""><div id="ground"></div>{"".join(body)}</div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {(chr(10) + '    ').join(js)}
    window.__timelines["{cid}"] = tl;
  </script>
</template>
"""

def mg_464():
    d = T["S034"]["dur"]; nums, js = stepped("c", count(464, 0.3, 2.0, 1), str)
    return "mg-s034", T["S034"]["start"], d, f"""<template>
  <style>
    {FONTCSS}
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    .lay {{ position: absolute; inset: 0; }}
    .lay > img {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; }}
    #cnt {{ position: absolute; left: 0; right: 0; top: 150px; height: 160px; text-align: center; mix-blend-mode: multiply; }}
    .slot {{ position: relative; display: inline-block; width: 3.3em; height: 1em; font-family: "PB", sans-serif; font-size: 150px; line-height: 1;
      color: {INK}; font-variant-numeric: tabular-nums; }}
    .num {{ position: absolute; left: 0; right: 0; top: 0; text-align: center; opacity: 0; }}
  </style>
  <div id="root" data-composition-id="mg-s034" data-width="1920" data-height="1080">
    <div id="m34-lay" class="clip lay" data-start="0" data-duration="{d:.3f}" data-track-index="1"><img id="m34-img" src="assets/img/mg_464.jpg" alt="S034"><div id="cnt"><span class="slot">{nums}</span></div></div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#m34-img", {{ scale: 1 }}, {{ scale: 1.015, duration: {d:.3f}, ease: "none" }}, 0);
    {(chr(10) + '    ').join(js)}
    window.__timelines["mg-s034"] = tl;
  </script>
</template>
"""

# ── 화면 텍스트(2026-12-02 합의) ──
# 요점 33곳. 조각마다 (글자, 샷, 들리는 낱말): 그 낱말이 들릴 때 0.3초 만에 들어온다.
# 낱말이 None이면 그 샷 말 첫머리(같은 샷의 다음 조각이면 앞 조각 0.35초 뒤). 낱말이 샷 끝에 들려 너무 짧게 보이는 곳은 None이나 다음 샷까지 늘림.
# 큰 글자 페이퍼로지 ExtraBold 100px, 작은 글자 Medium 44px. 밝은 장면은 주홍·먹 검정, 어두운 장면은 크림색.
# 그림의 빈 곳(윤곽이 적고 주홍이 없는 곳, 자막 띠 위)에 두고, 마지막 샷이 끝나기 0.2초 전에 사라진다.
NOTE_ROWS = [
    (("S001", "S002"), [("2주 묵은 팝콘", "S001", "2주")], []),
    (("S006", "S007"), [("큰 통", "S006", "큰 통"), (" vs 중간 통", "S007", "중간 통")], []),
    (("S011", "S012"), [("멈추는 이유", "S011", "멈추는")], [("포만감?", "S011", "포만감"), (" 빈 그릇?", "S012", "그릇이나")]),
    (("S016",), [("보이는 양", "S016", "그 모습이"), (" → 먹는 양?", "S016", "먹는 양")], []),
    (("S017", "S018"), [("실험 ① 다시 채워지는 그릇", "S017", None)], [("2005 · 미국 코넬대", "S017", "코넬대")]),
    (("S020", "S021"), [("식탁 아래 관", "S020", "관을")], [("줄어든 만큼 다시 채움", "S021", "채워지는")]),
    (("S025",), [("20분 식사", "S025", None)], []),
    (("S027", "S028"), [("배부른 느낌", "S027", "배부른")], [("두 집단 차이 없음", "S028", "차이가")]),
    (("S029",), [("73%?", "S029", "73%")], []),
    (("S031",), [("코넬대 · 연구 부정 발표", "S031", "연구 부정")], []),
    (("S033",), [("실험 ② 미리 등록한 재현", "S033", None)], [("방법·분석 계획을 먼저 공개", "S033", "미리 등록")]),
    (("S037", "S038"), [("73%", "S037", None), (" → 32%", "S037", "줄었")], []),
    (("S039",), [("효과는 남았다", "S039", "다시 확인")], [("크기는 작아짐", "S039", None)]),
    (("S041", "S042"), [("실험 ③ 영화관 팝콘", "S041", None)], [("갓 튀긴 vs 2주 된", "S042", "갓 튀긴")]),
    (("S044",), [("눅눅해도 큰 통", "S044", "큰 통"), (" → 더 많이", "S044", "더 많이")], []),
    (("S045",), [("※ 이후 논문 정정", "S045", None)], []),
    (("S048",), [("과학보다 먼저", "S048", "과학이나")], [("마케팅", "S048", "마케팅")]),
    (("S051", "S052", "S053"), [("두 봉지째", "S051", "두 봉지째"), (" = 욕심?", "S053", "욕심")], []),
    (("S055", "S056"), [("점보 팝콘", "S055", "점보")], []),
    (("S060",), [("이유 ① 느린 배부름 신호", "S060", None)], []),
    (("S062",), [("위 → 뇌", "S062", None), (" · 15~20분", "S062", "15분")], []),
    (("S065",), [("빠른 신호", "S065", None), (" = 비어가는 그릇", "S065", "그릇이")], []),
    (("S068", "S069", "S070"), [("이유 ② 단위 편향", "S068", "단위 편향")], [("한 그릇 = 한 번 먹을 양", "S069", "한 그릇")]),
    (("S071", "S072"), [("새 봉지 = 시작", "S071", "새로 시작")], [("남은 통 = 마무리", "S072", "하던 일")]),
    (("S074", "S075"), [("이유 ③ 습관", "S074", None)], []),
    (("S076", "S077", "S078"), [("실험 ④ 2011", "S076", "2011년"), (" · 영화관", "S076", "영화관"), (" vs 회의실", "S078", "회의실")], []),
    (("S079",), [("회의실에선 덜 먹음", "S079", None)], []),
    (("S081",), [("식사의 마침표", "S081", "식사의"), (" = 빈 그릇", "S081", None)], []),
    (("S084", "S085"), [("덜어 먹기", "S084", "덜어"), (" → 남은 양이 보임", "S085", "남았는지")], []),
    (("S088",), [("구우며 먹기", "S088", None), (" → 계속 채워짐", "S088", "계속")], []),
    (("S095",), [("먹을 만큼 접시에", "S095", "먹을 만큼")], []),
    (("S111",), [("오늘의 관찰", "S111", None)], []),
    (("S112", "S113", "S114"), [("속?", "S112", None), (" → 맛?", "S113", None), (" → 그릇?", "S114", "그릇이")], []),
]
NB, NS = 100, 44
CREAM = "#F3EBDD"
# 글자 색: 밝은 바탕(주홍 큰 글자·먹 검정 작은 글자, 종이색 테두리) / 어두운 바탕(크림색, 검은 그림자)
TONE = {False: f"--big:{VERM};--small:{INK};--halo:rgba(243,235,221,0.9)", True: f"--big:{CREAM};--small:{CREAM};--halo:rgba(0,0,0,0.6)"}
TONE_JS = {k: ", ".join(f'"{a}": "{b}"' for a, b in (kv.split(":", 1) for kv in v.split(";"))) for k, v in TONE.items()}
_FB = ImageFont.truetype(f"{A}/fonts/Paperlogy-8ExtraBold.ttf", NB)
_FM = ImageFont.truetype(f"{A}/fonts/Paperlogy-5Medium.ttf", NS)

def kw_time(sid, kw):
    caps = [c for c in CAPS if c["shot"] == sid]
    if kw is None: return caps[0]["start"] + 0.05
    for c in caps:
        i = c["text"].find(kw)
        if i >= 0: return c["start"] + (c["end"] - c["start"]) * i / max(1, len(c["text"]))
    raise SystemExit(f"화면 텍스트: {sid} 자막에 '{kw}'가 없음")

_MAPS = {}
def maps(sid):
    """1/4 크기 그림의 누적합: 밝기, 밝기², 윤곽(붐빔), 주홍 칸."""
    if sid not in _MAPS:
        rgb = np.asarray(Image.open(f"{A}/img/{sid}.jpg").convert("RGB").resize((480, 270), Image.BILINEAR)).astype(np.float64)
        g = rgb.mean(2)
        e = np.zeros_like(g); e[:, :-1] += np.abs(np.diff(g, axis=1)); e[:-1, :] += np.abs(np.diff(g, axis=0))
        red = ((rgb[..., 0] > 150) & (rgb[..., 1] < 130) & (rgb[..., 0] - rgb[..., 1] > 70)).astype(np.float64)
        ii = lambda a: np.pad(a.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
        _MAPS[sid] = [ii(a) for a in (g, g * g, e, red)]
    return _MAPS[sid]

def note_spot(shots, bw, bh):
    """그림의 빈 곳: 윤곽이 적고 주홍이 없는 곳. 양옆 여백과 위·아래 끝에 가까울수록 조금 낫게 친다(자막 띠 위 780까지)."""
    M, TOP, BOT = 96, 64, 780
    xs = np.arange(M, max(M, 1920 - M - bw) + 1, 32); ys = np.arange(TOP, max(TOP, BOT - bh) + 1, 24)
    best = None
    for x in xs:
        for y in ys:
            x0, y0, x1, y1 = int((x - 20) / 4), int((y - 20) / 4), int(min(1920, x + bw + 20) / 4), int(min(1080, y + bh + 20) / 4)
            x0, y0 = max(0, x0), max(0, y0); n = (x1 - x0) * (y1 - y0)
            sc, lums = 0.0, []
            for sid in shots:                       # 걸치는 샷 가운데 가장 붐비는 샷 기준
                G, G2, E, R = maps(sid)
                box = lambda I: I[y1, x1] - I[y0, x1] - I[y1, x0] + I[y0, x0]
                m = box(G) / n; sd = max(0.0, box(G2) / n - m * m) ** 0.5
                sc = max(sc, box(E) / n + 0.15 * sd + 60 * box(R) / n); lums.append(m)
            sc += 0.004 * min(x - M, 1920 - M - bw - x) + 0.003 * min(y - TOP, BOT - bh - y)
            if best is None or sc < best[0]: best = (sc, x, y, lums)
    _, x, y, lums = best
    return ("l" if x + bw / 2 <= 960 else "r"), float(x), float(y), lums

def notes():
    clips, js, info = [], [], []
    for n, (shots, big, small) in enumerate(NOTE_ROWS):
        nid = f"nt{n + 1:02d}"
        def timed(pieces, prev=None):
            out, psid = [], None
            for text, sid, kw in pieces:
                same = out and sid == psid
                t = (prev + 0.35) if (kw is None and same) else kw_time(sid, kw)   # 같은 샷의 다음 조각은 0.35초 뒤, 새 샷이면 그 샷 첫머리
                out.append((text, t)); prev, psid = t, sid
            return out
        B = timed(big); S = timed(small, B[0][1] + 0.25)
        if small and small[0][2] is None: S[0] = (S[0][0], B[-1][1] + 0.35)
        bt = "".join(p for p, _ in B); st = "".join(p for p, _ in S)
        bw = max(_FB.getlength(bt), _FM.getlength(st) if st else 0); bh = NB * 1.1 + (NS * 1.3 + 10 if st else 0) + 14
        spots = [note_spot((sid,), bw, bh) for sid in shots]   # 샷마다 그 샷의 빈 곳(컷에서 글자 자리도 옮긴다)
        al, x, y, _ = spots[0]
        darks = [sp[3][0] < 150 for sp in spots]   # 샷마다: 밝은 종이면 주홍·먹 검정, 아니면 크림색(주홍은 회색·어두운 바탕에서 잘 안 읽힘)
        dark = darks[0]
        t0 = min(t for _, t in B + S) - 0.05
        end = T[shots[-1]]["start"] + T[shots[-1]]["dur"]
        def spans(pieces, pfx):
            h = []
            for k, (txt, _) in enumerate(pieces):
                sy = "".join(f'<span class="sy">{html.escape(c)}</span>' for c in txt)
                h.append(f'<span id="{nid}-{pfx}{k}" class="pc">{sy}</span>')
            return "".join(h)
        ulw = _FB.getlength(bt)
        body = f'<div class="big">{spans(B, "b")}</div><div id="{nid}-ul" class="ul" style="width:{ulw:.0f}px;{"margin-left:auto;" if al == "r" else ""}"></div>'
        if S: body += f'<div class="small">{spans(S, "s")}</div>'
        cls = f"note {al}"
        clips.append(f'    <div id="{nid}" class="clip {cls}" data-start="{t0:.3f}" data-duration="{end - t0:.3f}" data-track-index="1" '
                     f'style="left:{x:.0f}px;top:{y:.0f}px;width:{bw:.0f}px;text-align:{ {"l": "left", "r": "right", "c": "center"}[al] }"><div id="{nid}-in" class="in" style="{TONE[dark]}">{body}</div></div>')
        for k in range(1, len(shots)):   # 컷마다: 그 샷의 빈 곳으로 옮기고, 바탕이 바뀌면 글자 색도 바꾼다
            ak, xk, yk, _ = spots[k]; tk = T[shots[k]]["start"]
            js.append(f'tl.set("#{nid}-in", {{ x: {xk - x:.0f}, y: {yk - y:.0f}, textAlign: "{ {"l": "left", "r": "right"}[ak] }", {TONE_JS[darks[k]]} }}, {tk:.3f});')
            js.append(f'tl.set("#{nid}-ul", {{ marginLeft: "{"auto" if ak == "r" else "0px"}" }}, {tk:.3f});')
        for k, (_, t) in enumerate(B):
            js.append(f'tl.fromTo("#{nid}-b{k} .sy", {{ yPercent: 110 }}, {{ yPercent: 0, duration: 0.3, ease: "power3.out", stagger: 0.025 }}, {t:.3f});')
        acc = ""
        for k, (txt, t) in enumerate(B):   # 밑줄은 조각이 나올 때마다 그 글자 길이만큼 늘어난다
            acc += txt; f = _FB.getlength(acc) / max(1.0, ulw)
            js.append((f'tl.fromTo("#{nid}-ul", {{ scaleX: 0 }}, ' if k == 0 else f'tl.to("#{nid}-ul", ') + f'{{ scaleX: {f:.3f}, duration: 0.3, ease: "power2.out" }}, {t + 0.12:.3f});')
        for k, (_, t) in enumerate(S):
            js.append(f'tl.fromTo("#{nid}-s{k} .sy", {{ yPercent: 110 }}, {{ yPercent: 0, duration: 0.28, ease: "power3.out", stagger: 0.015 }}, {t:.3f});')
        js.append(f'tl.to("#{nid}-in", {{ opacity: 0, duration: 0.2, ease: "power1.in" }}, {end - 0.4:.3f});')
        info.append({"id": nid, "shots": list(shots), "big": bt, "small": st, "start": round(t0, 2), "end": round(end, 2), "spot": [[round(sp[1]), round(sp[2])] for sp in spots], "dark": [bool(d) for d in darks]})
    NOTES_INFO.extend(info)
    return f"""<template>
  <style>
    {FONTCSS}
    #root {{ position: absolute; inset: 0; }}
    .note {{ position: absolute; }}
    .note .in {{ width: 100%; }}
    .note .big {{ font-family: "PB", sans-serif; font-size: {NB}px; line-height: 1.1; color: var(--big); white-space: pre; overflow: hidden; padding: 0.1em 0.2em 0.12em; margin: -0.1em -0.2em -0.06em;
      text-shadow: 0 0 14px var(--halo), 0 0 4px var(--halo); }}
    .note .small {{ font-family: "PM", sans-serif; font-size: {NS}px; line-height: 1.3; color: var(--small); white-space: pre; overflow: hidden; margin-top: 10px; padding: 0 0.2em; margin-left: -0.2em; margin-right: -0.2em;
      text-shadow: 0 0 12px var(--halo), 0 0 3px var(--halo); }}
    .note .sy {{ display: inline-block; }}
    .note .ul {{ height: 7px; background: {VERM}; transform-origin: 0 50%; margin-top: 6px; }}
  </style>
  <div id="root" data-composition-id="notes" data-width="1920" data-height="1080">
{chr(10).join(clips)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {(chr(10) + '    ').join(js)}
    window.__timelines["notes"] = tl;
  </script>
</template>
"""
NOTES_INFO = []

def captions():
    groups, js = [], []
    for i, cp in enumerate(CAPS):
        gid = f"cap-{i:03d}"; du = cp["end"] - cp["start"]
        groups.append(f'    <div id="{gid}" class="clip cap" data-start="{cp["start"]:.3f}" data-duration="{du:.3f}" data-track-index="1"><span id="{gid}-t" class="cap-t">{html.escape(cp["text"])}</span></div>')
        js.append(f'tl.fromTo("#{gid}-t", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.12, ease: "power2.out" }}, {cp["start"]:.3f});')
        js.append(f'tl.to("#{gid}-t", {{ opacity: 0, duration: 0.12, ease: "power2.in" }}, {cp["end"] - 0.12:.3f});')
    return f"""<template>
  <style>
    @font-face {{ font-family: "Pretendard"; src: url('assets/fonts/Pretendard-Medium.otf'); font-weight: 500; }}
    #root {{ position: absolute; inset: 0; }}
    .cap {{ position: absolute; left: 0; right: 0; bottom: 96px; text-align: center; overflow: visible; }}
    .cap-t {{
      display: inline-block; max-width: 1560px; padding: 10px 30px 13px; border-radius: 6px;
      background: rgba(18, 16, 14, 0.62); color: #F3EBDD;
      font-family: "Pretendard", sans-serif; font-weight: 500; font-size: 54px; line-height: 1.38; letter-spacing: -0.01em;
      word-break: keep-all; text-wrap: balance;
    }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1920" data-height="1080">
{chr(10).join(groups)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {(chr(10) + '    ').join(js)}
    window.__timelines["captions"] = tl;
  </script>
</template>
"""

HOSTS = []
for k, shots in enumerate(SECS):
    cid, st, du, body = scene(k, shots)
    open(f"{HERE}/compositions/{cid}.html", "w").write(body)
    HOSTS.append((cid, st, du, 1 + k % 2, 1 + k, "graphics"))
for cid, st, du, body in (mg_bars("S026", [], 0), mg_464(), mg_bars("S036", [0], 1)):
    open(f"{HERE}/compositions/{cid}.html", "w").write(body)
    HOSTS.append((cid, st, du, 3, 20, "graphics"))
HOSTS.append(("intro", T["S013"]["start"], INTRO["duration"], 3, 20, "graphics"))   # compositions/intro.html은 make_intro.py가 만든다
if os.path.exists(f"{HERE}/compositions/mg-greeting.html"): os.remove(f"{HERE}/compositions/mg-greeting.html")   # 옛 첫 인사
open(f"{HERE}/compositions/notes.html", "w").write(notes())
HOSTS.append(("notes", 0.0, TOTAL, 5, 25, "graphics"))
open(f"{HERE}/compositions/captions.html", "w").write(captions())
HOSTS.append(("captions", 0.0, TOTAL, 4, 30, "captions"))

hosts = "\n".join(
    f'      <div id="h-{c}" data-composition-id="{c}" data-composition-src="compositions/{c}.html" data-start="{st:.3f}" data-duration="{du:.3f}" '
    f'data-track-index="{lane}" data-track-kind="{kind}" data-width="1920" data-height="1080" style="z-index:{z}"></div>' for c, st, du, lane, z, kind in HOSTS)
open(f"{HERE}/index.html", "w").write(f"""<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <!-- 먹는마음 수프·팝콘 편 본편. build.py가 만든다: 고칠 때는 build.py를 고치고 다시 실행한다. -->
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 1920px; height: 1080px; overflow: hidden; background: #000; }}
      #root {{ width: 100%; height: 100%; position: relative; background: #000; }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL:.3f}" data-width="1920" data-height="1080">
{hosts}
      <audio id="mix" class="clip" src="assets/audio/mix.wav" data-start="0" data-duration="{TOTAL:.3f}" data-media-start="0" data-volume="1" data-track-index="10"></audio>
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
""")

json.dump({"total": TOTAL, "shots": T, "scenes": SCENE, "captions": CAPS, "replaced": REPLACED, "notes": NOTES_INFO, "narration_lufs": round(NARR, 2),
           "music": {"C_MODE": C_MODE, "C_CHANGE": C_CHANGE, "C_media_start": round(c_media, 2), "C_used": round(lenC, 2), "E_media_start": round(e0, 2)},
           "master": {"i": i1, "tp": tp, "gain": round(gain, 2)}},
          open(f"{HERE}/timing.json", "w"), ensure_ascii=False, indent=1)
print(f"전체 {TOTAL:.1f}초({int(TOTAL // 60)}분 {TOTAL % 60:.1f}초), 자막 {len(CAPS)}개, 장면 파일 {len(HOSTS)}개")
print(f"내레이션 {NARR:.1f} LUFS(스테레오), 최종 {i1:.1f} LUFS, 최대 {tp:.1f}dBTP")
print(f"C곡: C48 {S0('C48'):.1f}s, C54 {S0('C54'):.1f}s(C48에서 {S0('C54') - S0('C48'):.1f}초 뒤), C64 끝 {S1('C64'):.1f}s(필요 {S1('C64') - S0('C48'):.1f}초), 쓴 길이 {lenC:.1f}초")
for sid, a, b in REPLACED: print(f"  자막 숫자 {sid}: {a} → {b}")
