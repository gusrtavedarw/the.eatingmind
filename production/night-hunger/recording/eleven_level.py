# 먹는마음 2편의 일레븐랩스 내레이션은 숨을 지운 뒤 두 벌 모두 음량을 맞춘다(2026-12-11 합의).
# 통합 음량을 재서 -16 LUFS가 되도록 소리를 키우거나 줄이고, 순간 최대는 -1.5dBTP 아래로 누른 뒤 48kHz 모노 wav로 쓴다.
# 누른 만큼 작아져 목표에서 0.3LU 넘게 벗어나면 세 번까지 다시 고친다. 숨소리 처리는 하지 않는다.
# 실행(저장소 루트): .venv/bin/python -I production/night-hunger/recording/eleven_level.py <입력(mp3·wav)> <출력.wav>
import json, subprocess, sys

TARGET, PEAK = -16.0, -1.5

def measure(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "loudnorm=print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    s = r.stderr
    d = json.loads(s[s.rindex("{"):s.rindex("}") + 1])
    return float(d["input_i"]), float(d["input_tp"])

def level(src, out, gain):
    lim = 10 ** ((PEAK - 0.5) / 20)  # 샘플 최대로 누르므로 0.5dB 여유를 둔다
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                    f"volume={gain:.2f}dB,alimiter=limit={lim:.4f}:attack=5:release=50:level=disabled",
                    "-ar", "48000", "-ac", "1", out], check=True)

src, out = sys.argv[1:3]
i0, _ = measure(src)
gain = TARGET - i0
level(src, out, gain)
i1, tp = measure(out)
for _ in range(3):
    if abs(i1 - TARGET) <= 0.3: break
    gain += TARGET - i1
    level(src, out, gain)
    i1, tp = measure(out)
print(f"{out}: {i0:.1f} → {i1:.1f} LUFS, 최대 {tp:.1f}dBTP, 키운 양 {gain:+.1f}dB")
