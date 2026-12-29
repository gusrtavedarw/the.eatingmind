#!/usr/bin/env python3
"""먹는마음 첫 인사 모션그래픽(8초, 연출 A '마침표 하나')을 만든다.

그림 칸 9개는 objects/의 채널 공용 그림을 쓴다. 편별 intro.json에는 목소리·소리를 적는다.
기존 intro.json에 images가 있으면 그 편의 그림과 hint를 그대로 쓴다.

  .venv/bin/python production/brand/intro/make_intro.py production/soup-popcorn/intro.json
      → 이 폴더(production/brand/intro)에 미리보기 프로젝트(index.html, 목소리까지 섞은 소리)
  .venv/bin/python production/brand/intro/make_intro.py production/soup-popcorn/intro.json --out <프로젝트>
      → 그 HyperFrames 프로젝트에 compositions/intro.html, assets/intro/를 쓴다.
        소리는 목소리 없이 assets/intro/intro_fx.wav로 쓰고, 목소리 자리는 intro.json(결과)에 적는다.
"""
import json, sys, shutil, argparse
from pathlib import Path
import numpy as np
from PIL import Image, ImageFont
from scipy import ndimage
from scipy.signal import lfilter
import librosa, soundfile as sf

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FONTS = Path.home() / "Library/Fonts"
SOUND_RAW = HERE / "assets/sound_raw"
OBJECTS = ("plate", "bowl", "burst1", "burst2", "burst3", "burst4", "pair_a", "pair_b", "care")

DUR = 8.0
FADE_OUT = 0.4   # 끝에서 다음 장면으로 디졸브
W, H = 1920, 1080
INK, VERM, BG = "#151413", "#D2452B", "#FFFFFF"
SR = 48000

# 목소리 자리(초). 줄 1 "먹는 마음을 이해하고, 나를 돌보는 지식", 줄 2 "안녕하세요, 먹는마음의 구스타브입니다"
V1, V2 = 0.85, 4.40
# 낱말이 들리는 때(목소리 안 시각 + 자리). 수프·팝콘 편 S013·S014의 에너지 골로 잰 값
T_W1, T_W2, T_W3, T_W4, T_W5 = V1 + 0.04, V1 + 0.77, V1 + 1.60, V1 + 1.97, V1 + 2.40
T_HELLO, T_NAME, T_GUS = V2 + 0.05, V2 + 0.73, V2 + 1.51

FB = FONTS / "Paperlogy-8ExtraBold.ttf"
FM = FONTS / "Paperlogy-5Medium.ttf"
_fb = ImageFont.truetype(str(FB), 1000)
ASC, DESC = (v / 1000 for v in _fb.getmetrics())


def text_w(s, size, font=_fb):
    return sum(font.getlength(c) for c in s) * size / 1000


def top_for_baseline(baseline, size):
    # line-height: 1 일 때 글자 상자 맨 위에서 기준선까지 = (1 - (asc+desc))/2 + asc
    return baseline - size * ((1 - (ASC + DESC)) / 2 + ASC)


# ---------- 그림: 종이색을 흰색으로 펴고, 대상만 오려 흰 바탕에 둔다 ----------
def prep(src, hint, out):
    im = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
    h0, w0, _ = im.shape
    edge = np.concatenate([im[:24].reshape(-1, 3), im[-24:].reshape(-1, 3), im[:, :24].reshape(-1, 3), im[:, -24:].reshape(-1, 3)])
    paper = np.median(edge, axis=0)
    wb = np.clip(im / paper * 255.0 * (255 / 236.0), 0, 255)
    lum, sat = wb.mean(2), wb.max(2) - wb.min(2)
    ink = ndimage.binary_opening((lum < 205) | (sat > 70), iterations=1)
    x0, y0, x1, y1 = int(hint[0] * w0), int(hint[1] * h0), int(hint[2] * w0), int(hint[3] * h0)
    sub = np.zeros_like(ink); sub[y0:y1, x0:x1] = ink[y0:y1, x0:x1]
    lab, n = ndimage.label(ndimage.binary_dilation(sub, iterations=8))
    sizes = ndimage.sum(sub, lab, range(1, n + 1))
    keep = [i + 1 for i, s in enumerate(sizes) if s >= 0.03 * sizes.max()]
    obj = np.isin(lab, keep)
    soft = ndimage.gaussian_filter(ndimage.binary_dilation(obj, iterations=10).astype(np.float32), 6)
    wb = wb * soft[..., None] + 255 * (1 - soft[..., None])
    ys, xs = np.where(obj & sub)
    pad = 28
    by0, by1 = max(0, ys.min() - pad), min(h0, ys.max() + pad)
    bx0, bx1 = max(0, xs.min() - pad), min(w0, xs.max() + pad)
    crop = wb[by0:by1, bx0:bx1]
    return save_object(crop, out)


def prep_object(src, out):
    """흰 단색 바탕 그림을 여백만 잘라 쓰고, 얇은 먹선과 내부 흰 부분은 보존한다."""
    with Image.open(src) as source:
        image = np.asarray(source.convert("RGB"), dtype=np.float32)
    border = np.concatenate((image[0], image[-1], image[:, 0], image[:, -1]))
    paper = np.maximum(np.median(border, axis=0), 1.0)
    white = np.clip(image * (255.0 / paper), 0, 255)
    # 흰 바탕의 미세한 밝기 차는 없애고 잉크 경계의 안티앨리어싱을 남긴다.
    white = np.clip((white - 1) * (255.0 / 250.0), 0, 255)
    ink = white.min(axis=2) < 222
    if not ink.any():
        raise ValueError(f"오브제에 잉크가 없습니다: {src}")
    ys, xs = np.where(ink)
    h, w = ink.shape
    pad = 28
    crop = white[max(0, ys.min() - pad):min(h, ys.max() + pad + 1),
                 max(0, xs.min() - pad):min(w, xs.max() + pad + 1)]
    if src.stem == "plate":
        # 첫 컷은 고정 너비로 접시를 놓으므로 원형이 1080px 세로 화면 안에 들게 여백을 둔다.
        sides = max(0, (round(crop.shape[0] * 1.25) - crop.shape[1] + 1) // 2)
        crop = np.pad(crop, ((0, 0), (sides, sides), (0, 0)), constant_values=255)
    return save_object(crop, out)


def save_object(crop, out):
    r, g, b = crop[..., 0], crop[..., 1], crop[..., 2]
    acc = (r > 150) & (g < 140) & (b < 120) & (r - g > 70)
    if acc.sum() > 30:
        ay, ax = ndimage.center_of_mass(acc)
    else:
        ay, ax = crop.shape[0] / 2, crop.shape[1] / 2
    Image.fromarray(crop.astype(np.uint8)).save(out, optimize=True)
    return {"w": crop.shape[1], "h": crop.shape[0], "ax": float(ax), "ay": float(ay)}


# ---------- 소리 ----------
def kfilter(x):
    x = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585], x, axis=0)
    return lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621], x, axis=0)


def lufs(x):
    z = (kfilter(x.astype(np.float64)) ** 2).sum(1); c = np.concatenate([[0], np.cumsum(z)])
    w, h = int(0.4 * SR), int(0.1 * SR)
    p = np.array([c[-1] / max(1, len(z))]) if len(z) < w else (lambda i: (c[i + w] - c[i]) / w)(np.arange(0, len(z) - w + 1, h))
    L = -0.691 + 10 * np.log10(p + 1e-15); p = p[L > -70]
    if len(p) == 0: return -70.0
    rel = -0.691 + 10 * np.log10(p.mean()) - 10
    return -0.691 + 10 * np.log10(p[-0.691 + 10 * np.log10(p) > rel].mean())


def load(path):
    y, _ = librosa.load(str(path), sr=SR, mono=False)
    y = np.atleast_2d(y).T
    return (np.repeat(y, 2, 1) if y.shape[1] == 1 else y[:, :2]).astype(np.float32)


# 효과음이 맞는 순간: (시각, 종류). 소리의 가장 큰 곳을 이 시각에 맞춘다.
# 점이 앉을 때 drop, 글자가 바뀔 때 whoosh, 그림이 0.12초씩 바뀔 때 tick, 흰색으로 터질 때 zoom
SFX = [(0.24, "drop"), (0.42, "tick"), (0.54, "tick"), (0.66, "tick"), (0.78, "tick"),
       (1.09, "drop"), (T_W2, "whoosh"), (T_W3, "whoosh"), (T_W5, "whoosh"),
       (T_W5 + 0.20, "drop"), (4.26, "zoom"), (T_NAME, "whoosh"), (5.60, "drop"), (T_GUS, "tick")]
SFX_PEAK = {"drop": -5.5, "whoosh": -7.5, "tick": -7.0, "zoom": -5.0}   # 최대 크기(dBFS). 곡의 타악기 최대(약 -11)보다 4~6dB 위
MUSIC_LUFS = -21.0


def fx_mix(sound):
    n = int(DUR * SR)
    out = np.zeros((n, 2), np.float32)
    m = load(SOUND_RAW / f"{sound['music']}.mp3")[:n]
    m = m * 10 ** ((MUSIC_LUFS - lufs(m)) / 20)
    fade = np.ones(len(m), np.float32); k = int(0.5 * SR); fade[-k:] = np.linspace(1, 0, k)
    out[:len(m)] += m * fade[:, None]
    cache = {}
    for t, kind in SFX:
        if kind not in cache:
            y = load(SOUND_RAW / f"{sound[kind]}.mp3")
            cache[kind] = y * 10 ** ((SFX_PEAK[kind] - 20 * np.log10(np.abs(y).max() + 1e-9)) / 20)
        y = cache[kind]
        pk = int(np.argmax(np.abs(y).max(1)))          # 가장 큰 곳
        n0 = int(t * SR) - pk
        if n0 < 0: y, n0 = y[-n0:], 0
        nn = min(len(y), n - n0)
        out[n0:n0 + nn] += y[:nn]
    return out


# ---------- 화면 ----------
def build_html(img):
    """img: 칸 이름 → {file, w, h, ax, ay}. compositions/intro.html 문자열을 돌려준다."""
    els, tw = [], []          # 요소 HTML, 타임라인 줄
    def T(line): tw.append("    " + line)

    def place(key, el_id, cx, cy, width, anchor="center"):
        d = img[key]; s = width / d["w"]; hh = d["h"] * s
        if anchor == "accent":
            left, top = cx - d["ax"] * s, cy - d["ay"] * s
        else:
            left, top = cx - width / 2, cy - hh / 2
        els.append(f'<img id="{el_id}" class="im" src="assets/intro/{d["file"]}" alt="" style="left:{left:.1f}px;top:{top:.1f}px;width:{width:.1f}px">')
        return {"left": left, "top": top, "s": s, "ax": left + d["ax"] * s, "ay": top + d["ay"] * s, "w": width, "h": hh}

    def show(el_id, t0, t1):
        T(f'tl.set("#{el_id}", {{ opacity: 1 }}, {t0:.3f});')
        if t1 is not None: T(f'tl.set("#{el_id}", {{ opacity: 0 }}, {t1:.3f});')

    def word(wid, text, size, left, baseline, weight="b", color=INK, mask=True):
        top = top_for_baseline(baseline, size)
        spans = "".join(f'<span class="sy">{c}</span>' if c != " " else '<span class="sp"> </span>' for c in text)
        fam = "PB" if weight == "b" else "PM"
        cls = "word" if mask else "word free"
        els.append(f'<div id="{wid}" class="{cls}" style="left:{left:.1f}px;top:{top:.1f}px;font-size:{size}px;font-family:{fam};color:{color}"><div class="mask">{spans}</div></div>')

    def word_in(wid, t, stagger=0.045):
        T(f'tl.set("#{wid}", {{ opacity: 1 }}, {t - 0.001:.3f});')
        T(f'tl.fromTo("#{wid} .sy", {{ yPercent: 105 }}, {{ yPercent: 0, duration: 0.2, ease: "power3.out", stagger: {stagger} }}, {t:.3f});')

    def word_out(wid, t_next):
        # 다음 낱말이 들어오기 0.1초 전에 위로 빠진다
        t = t_next - 0.10
        T(f'tl.to("#{wid} .sy", {{ yPercent: -105, duration: 0.1, ease: "power2.in", stagger: 0.012 }}, {t:.3f});')
        T(f'tl.set("#{wid}", {{ opacity: 0 }}, {t_next + 0.02:.3f});')

    svg = []          # SVG 선
    def circle(cid, cx, cy, r, sw=2.5, color=INK):
        c = 2 * np.pi * r
        svg.append(f'<circle id="{cid}" cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-dasharray="{c:.1f}" stroke-dashoffset="{c:.1f}" transform="rotate(-90 {cx:.1f} {cy:.1f})" opacity="0"/>')
        return c
    def draw(cid, length, t0, dur, t_hide=None):
        T(f'tl.set("#{cid}", {{ opacity: 1 }}, {t0:.3f});')
        T(f'tl.to("#{cid}", {{ strokeDashoffset: 0, duration: {dur}, ease: "power2.inOut" }}, {t0:.3f});')
        if t_hide is not None: T(f'tl.set("#{cid}", {{ opacity: 0 }}, {t_hide:.3f});')

    DOT = 44   # 점 지름(px). 위치는 x, y(점의 가운데)
    CX, CY = W / 2, H / 2

    # ── 1. 여는 0.85초: 점이 떨어지고, 그림이 0.12초씩 바뀐다
    T(f'tl.fromTo("#dot", {{ x: {CX}, y: -60, scaleX: 0.8, scaleY: 1.25 }}, {{ y: {CY}, duration: 0.24, ease: "power2.in" }}, 0);')
    T(f'tl.to("#dot", {{ scaleX: 1.45, scaleY: 0.62, duration: 0.05, ease: "power1.out" }}, 0.24);')
    T(f'tl.to("#dot", {{ scaleX: 1, scaleY: 1, duration: 0.28, ease: "back.out(3)" }}, 0.29);')
    c0 = circle("c-open", CX, CY, 150)
    draw("c-open", c0, 0.32, 0.26, 0.42)
    p_plate = place("plate", "i-plate", CX, CY, 1180, "accent"); show("i-plate", 0.42, 0.54)
    p_b4 = place("burst4", "i-b4", CX, CY, 760, "accent"); show("i-b4", 0.54, 0.66)
    place("burst1", "i-b1", 470, 380, 420); place("burst2", "i-b2", 1450, 330, 300); place("burst3", "i-b3", 1400, 800, 380)
    for e in ("i-b1", "i-b2", "i-b3"): show(e, 0.66, 0.78)
    T('tl.fromTo(["#i-b1", "#i-b2", "#i-b3"], { scale: 0.86 }, { scale: 1, duration: 0.12, ease: "power2.out" }, 0.66);')

    # ── 2. "먹는 마음을 / 이해하고 / 나를 돌보는 / 지식"
    XL = 150
    S2 = 176
    BASE2 = 540 + 0.40 * S2
    p_bowl = place("bowl", "i-bowl", 1450, 560, 690, "accent")
    # 0.78: 가운데에 크게(그릇의 수프가 점 자리), 0.85~1.05: 오른쪽 자리로
    dx, dy = CX - p_bowl["ax"], CY - p_bowl["ay"]
    ox, oy = img["bowl"]["ax"] * p_bowl["s"], img["bowl"]["ay"] * p_bowl["s"]
    T(f'tl.set("#i-bowl", {{ transformOrigin: "{ox:.1f}px {oy:.1f}px", x: {dx:.1f}, y: {dy:.1f}, scale: 1.55, opacity: 1 }}, 0.78);')
    T(f'tl.to("#i-bowl", {{ x: 0, y: 0, scale: 1, duration: 0.24, ease: "power3.inOut" }}, 0.85);')
    T(f'tl.set("#i-bowl", {{ opacity: 0 }}, {T_W2:.3f});')
    # 점: 그릇 위로 튀었다가 수프에 떨어져 스며든다
    T(f'tl.to("#dot", {{ keyframes: [{{ x: {(CX + p_bowl["ax"]) / 2:.1f}, y: {p_bowl["ay"] - 330:.1f}, duration: 0.12, ease: "power2.out" }}, {{ x: {p_bowl["ax"]:.1f}, y: {p_bowl["ay"]:.1f}, duration: 0.12, ease: "power2.in" }}] }}, 0.85);')
    T('tl.to("#dot", { scale: 0, duration: 0.08, ease: "power2.in" }, 1.09);')
    svg.append(f'<ellipse id="ripple" cx="{p_bowl["ax"]:.1f}" cy="{p_bowl["ay"]:.1f}" rx="12" ry="4" fill="none" stroke="{INK}" stroke-width="2.5" opacity="0"/>')
    T('tl.set("#ripple", { opacity: 1 }, 1.09);')
    T('tl.to("#ripple", { attr: { rx: 190, ry: 46 }, opacity: 0, duration: 0.45, ease: "power2.out" }, 1.09);')

    word("w1", "먹는 마음을", S2, XL, BASE2); word_in("w1", T_W1); word_out("w1", T_W2)
    word("w2", "이해하고", S2, XL, BASE2); word_in("w2", T_W2); word_out("w2", T_W3)
    word("w3a", "나를", S2, XL, BASE2 - 0.62 * S2); word_in("w3a", T_W3); word_out("w3a", T_W5)
    word("w3b", "돌보는", S2, XL, BASE2 + 0.62 * S2); word_in("w3b", T_W4); word_out("w3b", T_W5)

    # 이해하고: 위(胃)에서 뇌로 선이 그려지고 점이 따라간다
    pa = place("pair_a", "i-pa", 1230, 690, 330, "accent")
    pb = place("pair_b", "i-pb", 1690, 400, 380)
    for e in ("i-pa", "i-pb"): show(e, T_W2, T_W3)
    T(f'tl.fromTo(["#i-pa", "#i-pb"], {{ scale: 0.9 }}, {{ scale: 1, duration: 0.2, ease: "power3.out", stagger: 0.05 }}, {T_W2:.3f});')
    A = np.array([pa["ax"], pa["ay"]]); B = np.array([pb["left"] + 0.03 * pb["w"], pb["top"] + 0.45 * pb["h"]])   # 뇌 그림 왼쪽에 남은 선 끝
    C = (A + B) / 2 + np.array([-120, -230])
    ts = np.linspace(0, 1, 41)
    pts = [(1 - t) ** 2 * A + 2 * (1 - t) * t * C + t ** 2 * B for t in ts]
    plen = float(sum(np.linalg.norm(pts[i + 1] - pts[i]) for i in range(len(pts) - 1)))
    svg.append(f'<path id="arc" d="M{A[0]:.1f},{A[1]:.1f} Q{C[0]:.1f},{C[1]:.1f} {B[0]:.1f},{B[1]:.1f}" fill="none" stroke="{INK}" stroke-width="2.5" stroke-dasharray="{plen:.1f}" stroke-dashoffset="{plen:.1f}" opacity="0"/>')
    draw("arc", plen, T_W2 + 0.04, 0.42, T_W3)
    T(f'tl.set("#dot", {{ x: {A[0]:.1f}, y: {A[1]:.1f} }}, {T_W2 + 0.02:.3f});')
    T(f'tl.to("#dot", {{ scale: 1, duration: 0.12, ease: "back.out(3)" }}, {T_W2 + 0.02:.3f});')
    kf = ", ".join(f'{{ x: {p[0]:.1f}, y: {p[1]:.1f} }}' for p in pts[::4][1:] + [pts[-1]])
    T(f'tl.to("#dot", {{ keyframes: [{kf}], duration: 0.42, ease: "power1.inOut" }}, {T_W2 + 0.06:.3f});')

    # 나를 돌보는: 숟가락 놓인 빈 그릇, 둘레에 원
    pc = place("care", "i-care", 1450, 600, 640, "accent")
    show("i-care", T_W3, T_W5)
    T(f'tl.fromTo("#i-care", {{ scale: 1.12 }}, {{ scale: 1, duration: 0.3, ease: "power3.out" }}, {T_W3:.3f});')
    T(f'tl.to("#dot", {{ x: {pc["ax"]:.1f}, y: {pc["ay"]:.1f}, duration: 0.16, ease: "power3.inOut" }}, {T_W3 - 0.02:.3f});')
    T(f'tl.to("#dot", {{ keyframes: [{{ y: {pc["ay"] - 70:.1f}, duration: 0.11, ease: "power2.out" }}, {{ y: {pc["ay"]:.1f}, duration: 0.11, ease: "power2.in" }}] }}, {T_W4:.3f});')
    c1 = circle("c-care", pc["ax"], pc["ay"], 250)
    draw("c-care", c1, T_W3 + 0.06, 0.4, T_W5)

    # 지식 + 마침표, 둘레에 그림 여섯 장
    S5 = 260
    w5 = text_w("지식", S5); L5 = CX - (w5 + 0.1 * S5 + DOT) / 2; BASE5 = CY + 0.40 * S5
    word("w5", "지식", S5, L5, BASE5); word_in("w5", T_W5, 0.06)
    PX, PY = L5 + w5 + 0.1 * S5 + DOT / 2, BASE5 - DOT / 2
    T(f'tl.to("#dot", {{ keyframes: [{{ x: {(pc["ax"] + PX) / 2:.1f}, y: {PY - 360:.1f}, duration: 0.11, ease: "power2.out" }}, {{ x: {PX:.1f}, y: {PY:.1f}, duration: 0.09, ease: "power2.in" }}] }}, {T_W5:.3f});')
    T(f'tl.to("#dot", {{ scaleX: 1.4, scaleY: 0.65, duration: 0.04 }}, {T_W5 + 0.20:.3f});')
    T(f'tl.to("#dot", {{ scaleX: 1, scaleY: 1, duration: 0.25, ease: "back.out(3)" }}, {T_W5 + 0.24:.3f});')
    ring = ["plate", "bowl", "burst1", "burst2", "burst3", "care"]
    R, RW = 470, 180
    items = []
    for i, k in enumerate(ring):
        ang = np.radians(-90 + 60 * i)
        cx, cy = CX + R * np.cos(ang), CY + R * np.sin(ang) * 0.78
        d = img[k]; s = RW / d["w"]; hh = d["h"] * s
        items.append(f'<img id="r{i}" class="ri" src="assets/intro/{d["file"]}" alt="" style="left:{cx - RW / 2:.1f}px;top:{cy - hh / 2:.1f}px;width:{RW}px">')
    els.append('<div id="ring-tilt"><div id="ring-spin">' + "".join(items) + "</div></div>")
    T(f'tl.set(".ri", {{ opacity: 1 }}, {T_W5:.3f});')
    T(f'tl.fromTo(".ri", {{ scale: 0 }}, {{ scale: 1, duration: 0.26, ease: "back.out(2)", stagger: 0.03 }}, {T_W5:.3f});')

    # ── 3. 링이 기울어 돌고, 마침표로 줌인해 주홍으로 찼다가 흰색으로 터진다
    T('tl.to("#ring-tilt", { rotationX: 62, duration: 0.3, ease: "power2.inOut" }, 3.56);')
    T('tl.to(".ri", { rotationX: -62, duration: 0.3, ease: "power2.inOut" }, 3.56);')
    T('tl.to("#ring-spin", { rotationZ: 160, duration: 0.6, ease: "power2.in" }, 3.56);')
    T('tl.to(".ri", { rotationZ: -160, duration: 0.6, ease: "power2.in" }, 3.56);')
    T(f'tl.to("#stage", {{ scale: 2.6, transformOrigin: "{PX:.1f}px {PY:.1f}px", duration: 0.3, ease: "power3.in" }}, 3.96);')
    els.append(f'<div id="fill" style="left:{PX - 50:.1f}px;top:{PY - 50:.1f}px"></div>')
    T('tl.set("#fill", { opacity: 1, scale: 0.44 }, 3.98);')
    T('tl.to("#fill", { scale: 60, duration: 0.28, ease: "power3.in" }, 3.98);')
    # 흰색 터짐(무대 밖, 위)
    T('tl.set("#burst", { opacity: 1 }, 4.26);')
    T('tl.fromTo("#burst", { scale: 0 }, { scale: 1, duration: 0.16, ease: "power2.out" }, 4.26);')
    T('tl.set("#stage", { opacity: 0 }, 4.42);')

    # ── 4. "안녕하세요" → "먹는마음." + "구스타브"
    S6 = 130
    w6 = text_w("안녕하세요", S6)
    word("w6", "안녕하세요", S6, CX - w6 / 2, CY + 0.40 * S6, mask=False)
    T(f'tl.set("#w6", {{ opacity: 1 }}, {T_HELLO - 0.001:.3f});')
    T(f'tl.fromTo("#w6 .sy", {{ scale: 0.4, opacity: 0 }}, {{ scale: 1, opacity: 1, duration: 0.24, ease: "back.out(2.4)", stagger: 0.05 }}, {T_HELLO:.3f});')
    T(f'tl.to("#w6 .sy", {{ scale: 0.6, opacity: 0, duration: 0.12, ease: "power2.in", stagger: 0.015 }}, {T_NAME - 0.1:.3f});')
    S7 = 230
    DOT7 = 0.17 * S7
    w7 = text_w("먹는마음", S7); L7 = CX - (w7 + 0.1 * S7 + DOT7) / 2; BASE7 = 500 + 0.40 * S7
    word("w7", "먹는마음", S7, L7, BASE7, mask=False)
    T(f'tl.set("#w7", {{ opacity: 1 }}, {T_NAME - 0.001:.3f});')
    T(f'tl.from("#w7 .sy:nth-child(1)", {{ x: -620, rotation: -14, duration: 0.36, ease: "expo.out" }}, {T_NAME:.3f});')
    T(f'tl.from("#w7 .sy:nth-child(2)", {{ y: -520, duration: 0.36, ease: "expo.out" }}, {T_NAME + 0.06:.3f});')
    T(f'tl.from("#w7 .sy:nth-child(3)", {{ y: 520, duration: 0.36, ease: "expo.out" }}, {T_NAME + 0.12:.3f});')
    T(f'tl.from("#w7 .sy:nth-child(4)", {{ x: 620, rotation: 14, duration: 0.36, ease: "expo.out" }}, {T_NAME + 0.18:.3f});')
    P7X, P7Y = L7 + w7 + 0.1 * S7 + DOT7 / 2, BASE7 - DOT7 / 2
    els.append(f'<div id="dot2" style="width:{DOT7:.1f}px;height:{DOT7:.1f}px;left:{-DOT7 / 2:.1f}px;top:{-DOT7 / 2:.1f}px"></div>')
    T(f'tl.set("#dot2", {{ opacity: 1 }}, 5.38);')
    T(f'tl.fromTo("#dot2", {{ x: {P7X:.1f}, y: -60, scaleX: 0.8, scaleY: 1.25 }}, {{ y: {P7Y:.1f}, duration: 0.22, ease: "power2.in" }}, 5.38);')
    T('tl.to("#dot2", { scaleX: 1.45, scaleY: 0.62, duration: 0.05, ease: "power1.out" }, 5.60);')
    T('tl.to("#dot2", { scaleX: 1, scaleY: 1, duration: 0.3, ease: "back.out(3)" }, 5.65);')
    S8 = 60
    w8 = text_w("구스타브", S8, ImageFont.truetype(str(FM), 1000))
    word("w8", "구스타브", S8, CX - w8 / 2, 728, weight="m")
    T(f'tl.set("#w8", {{ opacity: 1 }}, {T_GUS - 0.001:.3f});')
    T(f'tl.fromTo("#w8 .sy", {{ yPercent: 105 }}, {{ yPercent: 0, duration: 0.24, ease: "power3.out", stagger: 0.05 }}, {T_GUS:.3f});')
    svg2_start = len(svg)
    c2 = circle("c-end", P7X, P7Y, 38, sw=2)
    draw("c-end", c2, 6.35, 0.5)
    # 끝 0.4초: 통째로 옅어져 다음 장면(본편)으로 디졸브
    T(f'tl.to("#fadeall", {{ opacity: 0, duration: {FADE_OUT}, ease: "none" }}, {DUR - FADE_OUT:.3f});')

    stage_svg = "".join(svg[:svg2_start])
    end_svg = "".join(svg[svg2_start:])
    stage_els = [e for e in els if not any(k in e for k in ('id="w6"', 'id="w7"', 'id="w8"', 'id="dot2"'))]
    end_els = [e for e in els if any(k in e for k in ('id="w6"', 'id="w7"', 'id="w8"', 'id="dot2"'))]

    css = f"""
    @font-face {{ font-family: "PB"; src: url('assets/intro/Paperlogy-8ExtraBold.ttf'); }}
    @font-face {{ font-family: "PM"; src: url('assets/intro/Paperlogy-5Medium.ttf'); }}
    #root {{ position: absolute; inset: 0; overflow: hidden; }}
    #fadeall {{ position: absolute; inset: 0; background: {BG}; }}
    #in-all, #stage, #end {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; }}
    .im {{ position: absolute; opacity: 0; mix-blend-mode: multiply; }}
    #ring-tilt, #ring-spin {{ position: absolute; left: 0; top: 0; width: {W}px; height: {H}px; transform-style: preserve-3d; }}
    #stage {{ perspective: 1400px; }}
    .ri {{ position: absolute; opacity: 0; }}
    .word.free .mask {{ overflow: visible; }}
    svg.lines {{ position: absolute; left: 0; top: 0; }}
    .word {{ position: absolute; opacity: 0; line-height: 1; white-space: pre; }}
    .word .mask {{ overflow: hidden; padding-bottom: 0.08em; margin-bottom: -0.08em; }}
    .word .sy {{ display: inline-block; }}
    #dot {{ position: absolute; left: -22px; top: -22px; width: 44px; height: 44px; border-radius: 50%; background: {VERM}; }}
    #dot2 {{ position: absolute; border-radius: 50%; background: {VERM}; opacity: 0; }}
    #fill {{ position: absolute; width: 100px; height: 100px; border-radius: 50%; background: {VERM}; opacity: 0; }}
    #burst {{ position: absolute; left: {CX - 1300}px; top: {CY - 1300}px; width: 2600px; height: 2600px; border-radius: 50%; background: {BG}; opacity: 0; }}
"""
    html = f"""<template>
  <style>{css}  </style>
  <div id="root" data-composition-id="intro" data-width="{W}" data-height="{H}">
    <div id="in-all" class="clip" data-start="0" data-duration="{DUR}" data-track-index="1"><div id="fadeall">
      <div id="stage">
        {"".join(e for e in stage_els)}
        <svg class="lines" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{stage_svg}</svg>
        <div id="dot"></div>
      </div>
      <div id="burst"></div>
      <div id="end">
        {"".join(end_els)}
        <svg class="lines" width="{W}" height="{H}" viewBox="0 0 {W} {H}">{end_svg}</svg>
      </div>
    </div></div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
{chr(10).join(tw)}
    window.__timelines["intro"] = tl;
  </script>
</template>
"""
    return html


ROOT_HTML = """<!doctype html>
<html lang="ko">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <!-- 먹는마음 첫 인사 모션그래픽 미리보기. make_intro.py가 만든다: 고칠 때는 make_intro.py를 고치고 다시 실행한다. -->
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { margin: 0; width: 1920px; height: 1080px; overflow: hidden; background: #fff; }
      #root { width: 100%; height: 100%; position: relative; background: #fff; }
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="8" data-width="1920" data-height="1080">
      <div id="h-intro" data-composition-id="intro" data-composition-src="compositions/intro.html" data-start="0" data-duration="8" data-track-index="1" data-track-kind="graphics" data-width="1920" data-height="1080"></div>
      __AUDIO__
    </div>
    <script>
      const tl = gsap.timeline({ paused: true });
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--out")
    a = ap.parse_args()
    cfg_path = Path(a.config).resolve()
    ep = cfg_path.parent
    cfg = json.load(open(cfg_path))
    out = Path(a.out).resolve() if a.out else HERE
    adir = out / "assets/intro"; adir.mkdir(parents=True, exist_ok=True)
    (out / "compositions").mkdir(exist_ok=True)
    for f in (FB, FM): shutil.copy(f, adir / f.name)
    img = {}
    if "images" in cfg:
        for key, spec in cfg["images"].items():
            info = prep(ep / spec["src"], spec["hint"], adir / f"{key}.png")
            info["file"] = f"{key}.png"; img[key] = info
    else:
        for key in OBJECTS:
            filename = f"{key}.png"
            info = prep_object(HERE / "objects" / filename, adir / filename)
            info["file"] = filename; img[key] = info
    (out / "compositions/intro.html").write_text(build_html(img), encoding="utf-8")
    snd = cfg["sound"]
    result = {"duration": DUR, "fade_out": FADE_OUT, "voice": {"line1": V1, "line2": V2}, "images": img}
    if all(snd.get(k) for k in ("music", "drop", "whoosh", "tick", "zoom")):
        fx = fx_mix(snd)
        sf.write(adir / "intro_fx.wav", fx, SR, subtype="PCM_16")
        result["fx"] = "assets/intro/intro_fx.wav"
        if not a.out:   # 미리보기: 목소리까지 섞고 -14 LUFS로
            mix = fx.copy()
            for key, t0 in (("line1", V1), ("line2", V2)):
                y = load(ep / cfg["voice"][key]); n0 = int(t0 * SR); n = min(len(y), len(mix) - n0)
                mix[n0:n0 + n] += y[:n]
            mix *= 10 ** ((-14 - lufs(mix)) / 20)
            pk = np.abs(mix).max()
            if pk > 0.89: mix *= 0.89 / pk
            sf.write(adir / "intro_preview.wav", mix, SR, subtype="PCM_16")
            print("미리보기 소리", round(lufs(mix), 1), "LUFS")
    else:
        print("소리를 아직 고르지 않아 소리 파일은 만들지 않았습니다:", {k: v for k, v in snd.items()})
    if not a.out:
        audio = ('<audio id="mix" class="clip" src="assets/intro/intro_preview.wav" data-start="0" data-duration="8" '
                 'data-media-start="0" data-volume="1" data-track-index="10"></audio>') if (adir / "intro_preview.wav").exists() else ""
        (out / "index.html").write_text(ROOT_HTML.replace("__AUDIO__", audio), encoding="utf-8")
    json.dump(result, open(adir / "intro.json", "w"), ensure_ascii=False, indent=1)
    print("images", {k: (v["w"], v["h"], round(v["ax"]), round(v["ay"])) for k, v in img.items()})


if __name__ == "__main__":
    main()
