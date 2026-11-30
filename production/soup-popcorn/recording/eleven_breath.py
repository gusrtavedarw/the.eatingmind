# 일레븐랩스 내레이션의 숨을 지운다(2026-11-27 합의). breath.py는 쉬익 하는 잡음 같은 숨만 찾아서, 일레븐랩스 소리에서는 맨 앞 숨 하나만 잡았다.
# 받아쓰기 단어 시간으로 쉼 자리를 찾고, 그 안에서 목소리가 울리지 않는 가장 긴 구간을 쉼으로 본다.
# 쉼이 0.3초 이상이면 앞 말끝 뒤 0.12초부터 다음 말이 울리기 0.15초 앞까지를 무음으로 바꾼다(ㅅ·ㅎ·ㅊ 같은 첫소리를 깎지 않게). 이음매는 15ms.
# 받아쓰기 단어 안으로는 들어가지 않고(앞 단어 끝 0.05초 뒤 ~ 다음 단어 시작 0.05초 앞), 지울 자리가 0.2초보다 짧으면 건너뛴다.
# (첫 판은 쉼표 뒤 "맛이"의 "마"까지 목소리 없는 구간으로 잡아 깎았다. 2026-11-27 확인)
# 맨 앞 들숨과 맨 끝 날숨도 같은 여유로 지운다. 음량은 건드리지 않으니 뒤에 eleven_level.py로 맞춘다.
# 실행: VoiceStudio venv python eleven_breath.py <입력.wav> <출력.wav> [--report]
import sys
import numpy as np, soundfile as sf, librosa
from mlx_audio.stt.utils import load_model

TAIL, LEAD, MIN_PAUSE, MIN_CUT, WORD_PAD, FADE = 0.12, 0.15, 0.30, 0.20, 0.05, 0.015
inp, out = sys.argv[1:3]
y, sr = sf.read(inp, dtype="float32")
if y.ndim > 1: y = y.mean(axis=1)
hop = int(sr * 0.01)

asr = load_model("mlx-community/whisper-large-v3-turbo-asr-fp16")
words = [w for s in asr.generate(inp, language="ko", word_timestamps=True).segments for w in s.get("words", [])]
_, vflag, _ = librosa.pyin(y, fmin=65, fmax=350, sr=sr, frame_length=hop * 4, hop_length=hop)
n = len(vflag)

def longest_unvoiced(a, b):
    """프레임 a~b 안에서 목소리가 울리지 않는 가장 긴 구간(시작, 끝 프레임)."""
    best, i = (a, a), a
    while i < b:
        if not vflag[i]:
            j = i
            while j < b and not vflag[j]: j += 1
            if j - i > best[1] - best[0]: best = (i, j)
            i = j
        else: i += 1
    return best

cuts = []  # (시작 초, 끝 초)
first_v = next(i for i in range(n) if vflag[i])
last_v = max(i for i in range(n) if vflag[i])
cuts.append((0.0, min(first_v / 100 - LEAD, words[0]["start"] - WORD_PAD)))
for w1, w2 in zip(words, words[1:]):
    a = max(0, int((w1["end"] - 0.2) * 100)); b = min(n, int((w2["start"] + 0.2) * 100))
    if b - a < MIN_PAUSE * 100: continue
    pa, pb = longest_unvoiced(a, b)
    if (pb - pa) / 100 < MIN_PAUSE: continue
    s = max(pa / 100 + TAIL, w1["end"] + WORD_PAD)
    e = min(pb / 100 - LEAD, w2["start"] - WORD_PAD)
    if e - s >= MIN_CUT: cuts.append((s, e))
cuts.append((max(last_v / 100 + TAIL + 0.1, words[-1]["end"] + WORD_PAD), len(y) / sr))

res = y.copy(); k = int(sr * FADE); log = []
for s, e in cuts:
    A, B = max(0, int(s * sr)), min(len(y), int(e * sr))
    if B - A < 2 * k: continue
    peak = 20 * np.log10(np.max(np.abs(y[A:B])) + 1e-9)
    env = np.zeros(B - A, dtype="float32"); env[:k] = np.linspace(1, 0, k); env[-k:] = np.linspace(0, 1, k)
    res[A:B] *= env
    log.append(f"{s:6.2f}~{e:6.2f}s ({e - s:.2f}초, 지운 소리 최대 {peak:.0f}dBFS)")
sf.write(out, res, sr)
if "--report" in sys.argv: print("\n".join(log))
print(f"{out}: 쉼 {len(log)}곳의 숨을 지움")
