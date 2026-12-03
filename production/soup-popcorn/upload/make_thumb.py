# 수프·팝콘 편 유튜브 썸네일 시안을 만든다(2026-12-03 합의).
# 콘셉트 A·B·C마다 그림 2장: 그림체 문구 + 썸네일 구도 + 글자 없음 → gpt-image-2(codex, tools/gen-ref.sh) →
# 종이 질감 세기 2(<이름>_paper.png) → 자동 검수(<이름>.check.txt). 검수에 떨어지면 두 번까지 다시 그린다(앞 판은 <이름>_try1·_try2).
# 그림체 문구는 production/style/make_tests.py, 참조 그림·검수 도구는 storyboard/make_cuts.py와 같다.
# 글자는 그림 모델에 맡기지 않고 여기서 얹는다: 검은 바탕 왼쪽에 두 줄, 페이퍼로지 Black, 첫 줄 크림·둘째 줄 노랑, 3840×2160.
# 실행: .venv/bin/python -I production/soup-popcorn/upload/make_thumb.py draw [A1 B2 ...]     그림(이미 있으면 건너뜀)
#       .venv/bin/python -I production/soup-popcorn/upload/make_thumb.py text A=A1 B=B2 C=C1    글자 얹은 시안·비교 화면
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(EP, "storyboard"))
from make_cuts import COMMON, PAPER, NOTEXT, VARIANT, GEN, ENV, STYLE, STYLE_REFS, PAPER_PNG, OVERLAY, CHECK  # noqa: E402

OUT = os.path.join(HERE, "thumb"); os.makedirs(OUT, exist_ok=True)
TUB = os.path.join(EP, "shotlist", "gen", "S001.png")  # 영상 첫머리의 팝콘 통
RETRIES = 2
W, H = 3840, 2160
FONT = os.path.expanduser("~/Library/Fonts/Paperlogy-9Black.ttf")
CREAM, YELLOW = "#F3EBDD", "#F7C948"

FRAME = ("Thumbnail composition filling the entire 16:9 frame edge to edge, no border. The background is a deep black void like a dark stage, built from "
         "extremely dense cross-hatching that reads as near-solid black; no room, walls, furniture, seats, screen or horizon are visible. The subject is drawn "
         "large in the RIGHT half of the frame, lit by one soft light from the upper left. Keep the LEFT 45 percent of the frame empty black background with no "
         "objects and no bright details (large text is added there later). Keep the bottom-right corner free of important details.")
LEFT = "\n- the left part of the image is empty dark background with no objects"

# 콘셉트: (썸네일 문구 두 줄, 장면, 검수 기준)
CONCEPTS = {
"A": (("“아, 다 먹었네”", "배보다 통이 먼저 알았다"),
 "Subject (the hand finds the bottom): the same tall, slightly tapered plain paper popcorn tub as in the FIRST reference image, with no stripes, printing or text, "
 "standing on the black void and seen from slightly above so that we look down into its mouth. The tub is almost empty: only three or four popcorn kernels "
 "remain at its bottom. A bare right hand and forearm with no sleeve, entering from the right edge, reaches deep down into the tub; its fingertips touch the "
 "bottom of the tub beside the last kernels. A thin edge of light from the upper left catches the rim of the tub and the back of the hand in lines of bare "
 "paper white. No face, no body. The few remaining kernels are the only vermilion.",
 "- one plain paper popcorn tub in the right half of the image, seen from slightly above into its mouth\n"
 "- the tub is almost empty: only a few kernels at its bottom\n"
 "- exactly one bare hand reaching down into the tub, its forearm running to the image edge (the body outside the frame is expected)\n"
 "- no printing on the tub\n- only the few kernels are vermilion"),
"B": (("맛없는데", "왜 다 먹었지?"),
 "Subject (tasteless, yet finished): the same plain paper popcorn tub as in the FIRST reference image, with no stripes, printing or text, now lying on its side "
 "on the black void with its open mouth turned toward the viewer; its dark inside is empty except for a few crumbs, and a dark oil stain has soaked into the "
 "paper near the mouth. In front of the tub, a bare right hand with no sleeve, entering from the right edge, holds up between thumb and index finger one single "
 "stale popcorn kernel: shrunken, wrinkled and limp. A thin edge of light from the upper left outlines the fingertips and the rim of the tub in bare paper white. "
 "No face, no body. That one stale kernel is the only vermilion.",
 "- one plain paper popcorn tub lying on its side, its open mouth toward the viewer, empty inside\n"
 "- exactly one bare hand holding up one single popcorn kernel between thumb and index finger (the body outside the frame is expected)\n"
 "- no printing on the tub\n- only that one kernel is vermilion"),
"C": (("식사의 마침표,", "누가 찍었을까?"),
 "Subject (the full stop): the same plain round paper popcorn tub as in the FIRST reference image, with no stripes, printing or text, seen straight from above "
 "(top-down), so that its circular rim forms a large ring in the right half of the frame. The tub is completely empty: its inner walls are drawn in fine "
 "hatching that converges down to the round bottom. Exactly in the center of the round bottom sits one single popcorn kernel, small, compact and round like a "
 "full stop. No hands, no people. That one kernel is the only vermilion.",
 "- one round popcorn tub seen straight from above, empty inside, in the right half of the image\n"
 "- exactly one small kernel at the center of its bottom, and it is the only vermilion element\n"
 "- no hands or people\n- no printing on the tub"),
}
NAMES = [c + n for c in CONCEPTS for n in "12"]  # A1 A2 B1 B2 C1 C2


def path(name, suf=".png"):
    return os.path.join(OUT, name + suf)


def verdict(name):
    p = path(name, ".check.txt")
    lines = [l for l in open(p).read().splitlines() if l.startswith("VERDICT")] if os.path.exists(p) else []
    return lines[0].split(":", 1)[1].strip() if lines else ""


def draw(name):
    _, scene, brief = CONCEPTS[name[0]]
    prompt = " ".join([COMMON, PAPER, VARIANT["a"], FRAME, scene, NOTEXT, STYLE])
    with open(path(name, ".prompt.txt"), "w") as f: f.write(prompt + "\n")
    r = subprocess.run([GEN, ",".join([TUB] + STYLE_REFS), prompt, path(name)], capture_output=True, text=True, env=ENV)
    with open(path(name, ".log"), "w") as f: f.write(r.stdout + r.stderr)
    if r.returncode or not os.path.exists(path(name)): return False
    subprocess.run([sys.executable, OVERLAY, PAPER_PNG, path(name), path(name, "_paper.png")], check=True, capture_output=True)
    for _ in range(2):  # 검수가 판정을 못 내면 한 번 더
        r = subprocess.run([CHECK, path(name), brief + LEFT], capture_output=True, text=True, env=ENV)
        with open(path(name, ".check.txt"), "w") as f: f.write(r.stdout + r.stderr)
        if verdict(name): break
    return True


def job(name):
    if not os.path.exists(path(name)) and not draw(name):
        return f"{name}: FAIL to draw (see .log)"
    tries = 0
    while verdict(name) == "FAIL" and tries < RETRIES:  # 앞 판은 _try1·_try2로 남기고 다시 그린다
        tries += 1
        for suf in (".png", "_paper.png", ".check.txt", ".log"):
            if os.path.exists(path(name, suf)): shutil.move(path(name, suf), path(name, f"_try{tries}{suf}"))
        if not draw(name): return f"{name}: FAIL to draw (see .log)"
    return f"{name}: {verdict(name) or 'NO VERDICT'}" + (f" (다시 그림 {tries}번)" if tries else "")


def compose(concept, name):
    """고른 그림을 3840×2160으로 키우고 왼쪽에 두 줄 글자를 얹는다."""
    img = Image.open(path(name, "_paper.png")).convert("RGB").resize((W, H), Image.LANCZOS)
    shade = Image.linear_gradient("L").rotate(-90, expand=True).resize((W, H))  # 왼쪽일수록 조금 어둡게(글자 대비)
    shade = shade.point(lambda v: int(max(0, v - 100) * 0.75))  # 왼쪽 끝 45% → 화면 60% 지점에서 0
    img = Image.composite(Image.new("RGB", (W, H), "black"), img, shade)
    lines = CONCEPTS[concept][0]
    probe = ImageFont.truetype(FONT, 100)
    widest = max(probe.getlength(t) for t in lines)
    size = min(330, int(100 * W * 0.54 / widest))
    font = ImageFont.truetype(FONT, size)
    x, gap = int(W * 0.05), int(size * 1.18)
    y0 = H // 2 - gap  # 두 줄을 세로 가운데에
    glow = Image.new("L", (W, H), 0)
    gd = ImageDraw.Draw(glow)
    for i, t in enumerate(lines): gd.text((x, y0 + i * gap), t, font=font, fill=255, anchor="lm")
    glow = glow.filter(ImageFilter.GaussianBlur(size // 10)).point(lambda v: int(v * 0.8))
    img = Image.composite(Image.new("RGB", (W, H), "black"), img, glow)
    d = ImageDraw.Draw(img)
    for i, (t, c) in enumerate(zip(lines, (CREAM, YELLOW))): d.text((x, y0 + i * gap), t, font=font, fill=c, anchor="lm")
    out = os.path.join(OUT, f"시안_{concept}.png")
    img.save(out)
    return out


def sheets(picks):
    """시안 3장 비교(큰 화면)와 휴대폰 크기 미리보기."""
    label = ImageFont.truetype(FONT, 40)
    drafts = {c: Image.open(os.path.join(OUT, f"시안_{c}.png")) for c in picks}
    tw, th, pad, band = 1280, 720, 40, 80
    sheet = Image.new("RGB", (pad + len(drafts) * (tw + pad), band + th + pad), "white")
    d = ImageDraw.Draw(sheet)
    for i, (c, im) in enumerate(drafts.items()):
        x = pad + i * (tw + pad)
        d.text((x, 20), f"{c} ({picks[c]})", font=label, fill="black")
        sheet.paste(im.resize((tw, th), Image.LANCZOS), (x, band))
    sheet.save(os.path.join(OUT, "시안_비교.jpg"), quality=88)
    # 휴대폰(2배 화면): 홈 피드는 화면 폭 가득(약 720px), 추천 목록은 168×94pt(336×189px)
    fw, fh, lw, lh = 720, 405, 336, 189
    phone = Image.new("RGB", (pad * 3 + fw + lw, band + len(drafts) * (fh + pad)), "#0F0F0F")
    d = ImageDraw.Draw(phone)
    d.text((pad, 20), "홈 피드", font=label, fill="#F1F1F1"); d.text((pad * 2 + fw, 20), "추천 목록", font=label, fill="#F1F1F1")
    for i, (c, im) in enumerate(drafts.items()):
        y = band + i * (fh + pad)
        phone.paste(im.resize((fw, fh), Image.LANCZOS), (pad, y))
        phone.paste(im.resize((lw, lh), Image.LANCZOS), (pad * 2 + fw, y))
        d.text((pad * 2 + fw, y + lh + 16), c, font=label, fill="#AAAAAA")
    phone.save(os.path.join(OUT, "시안_휴대폰.jpg"), quality=88)


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "draw":
        with ThreadPoolExecutor(3) as ex:
            for line in ex.map(job, args or NAMES): print(line, flush=True)
    elif cmd == "text":
        picks = dict(a.split("=") for a in args)
        for c, n in picks.items(): print(compose(c, n))
        sheets(picks); print("시안_비교.jpg, 시안_휴대폰.jpg")
