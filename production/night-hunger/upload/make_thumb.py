# 먹는마음 2편 유튜브 썸네일. 콘셉트별 두 장, 2026-12-13 합의.
# 2편 샷과 같은 과슈 문구를 쓴다. 과슈 붓결을 살리기 위해 1편의 종이 질감 합성은 생략한다.
# 자동 검수에 떨어지면 두 번까지 다시 그리고, 이전 그림과 기록은 _try1·_try2로 남긴다.
# 저장소 루트에서 실행한다.
# CODEX_MODEL=gpt-6.1-sol .venv/bin/python -I production/night-hunger/upload/make_thumb.py draw [A1 B2 ...]
# .venv/bin/python -I production/night-hunger/upload/make_thumb.py text --board "/경로/thumbs_board.jpg"
import argparse
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
EP = HERE.parent
TOOLS = EP.parent.parent / "tools"
OUT = HERE / "thumb"
RAMEN_REF = EP / "style/ramen_ref.png"
CHARACTER_SHEET = EP / "style/character_sheet.png"
ENV = dict(os.environ, CODEX_MODEL="gpt-6.1-sol")
RETRIES = 2
FONT = Path("~/Library/Fonts/Paperlogy-9Black.ttf").expanduser()
W, H = 3840, 2160
CREAM, YELLOW = "#F3EBDD", "#F7C948"

# 출처: ../shotlist/gen_shots.py의 STYLE_NIGHT, NOTEXT, RAMEN.
STYLE_NIGHT = (
    "Style: original matte opaque gouache painting on warm, fine-grained cold-press paper, with soft dry-brush edges "
    "and no dark ink outlines. Restrained night palette: deep slate blue-black (#1F2833), muted blue-grey and teal "
    "shadows (#485E6B), warm cream highlights (#E8DFCE), and one small, localized pool of warm amber lamplight (#D89C4A). "
    "Use muted terracotta-vermilion (#C85A32) only on the specified subject; everything else stays within the slate, "
    "teal, cream and amber range. Mood: quiet, empathetic, slightly uncanny late-night stillness, never dramatic or "
    "gloomy. Simplified clean shapes with stable, believable perspective. Hands are softly simplified but anatomically "
    "correct and sit inside the warm light. No hatching or cross-hatching, no photographic rendering, no glossy oil-paint look."
)
NOTEXT = "No text, letters, numbers, logos or labels anywhere outside the stated packet printing exception."
RAMEN = (
    "Use the Jin Ramen spicy packet's red and yellow design from the reference photo. Keep the '진라면' and Ottogi "
    "('오뚜기') logos, the '맛있게 매운맛!' lettering and the '매운맛' label. Omit the lower-left certification and award "
    "badges, such as Brand Award and NCSI, and all small weight and labeling text along the bottom of the packet. "
    "Only the packet may carry printed text or any vermilion color."
)
FRAME = (
    "Generate a wide 16:9 thumbnail painting, edge to edge with no border. The leftmost 45 percent is uninterrupted "
    "deep slate blue-black (#1F2833), with only very subtle dark brush texture: no props, room lines, highlights, "
    "ambient glow, or text. Confine the large subject and all recognizable shapes to the right half of the frame. "
    "Use a simple blue-black nighttime kitchen background. Keep the extreme lower right corner clear of key details."
)
CLOCK = (
    "The round wall clock has a plain face with no numerals or text. It reads exactly 11:00: exactly two hands share "
    "a central pivot, the longer minute hand points vertically up and the shorter hour hand points northwest at the "
    "adjacent hour position, 30 degrees counterclockwise from vertical. No seconds hand."
)
CHECK_FRAME = (
    "- the leftmost 45% is empty dark blue-black background, without objects, bright details or lettering\n"
    "- large primary subject in the right half, with key details clear of the lower right corner\n"
    "- matte opaque gouache with restrained blue-black tones and vermilion restricted to the specified object"
)
CHECK_CLOCK = (
    "- a number-free clock reads eleven o'clock: long hand points straight up; the short hand is one hour position "
    "counterclockwise from vertical; no seconds hand"
)
CHECK_RAMEN = (
    "- one red-and-yellow Jin Ramen packet, with 진라면/오뚜기/맛있게 매운맛!/매운맛 printing allowed on the packet "
    "only; no certification, award or small bottom weight labels; no text or numerals elsewhere"
)

# 두 줄 문구, 참고 이미지, 장면, 검수 기준.
CONCEPTS = {
    "A": (
        ("저녁 먹었는데", "또 배고픈 이유"), (RAMEN_REF,),
        "A single sealed Jin Ramen spicy packet rests on the right-side counter beneath a small warm under-cabinet "
        "light. The bright packet is the foreground focus and the only vermilion. Its recognizable front design "
        "faces the viewer. A plain wall clock is visible behind it in cool shadow, with its two hands still legible. "
        "The counter and cabinet emerge from darkness on the right only. No people, hands or other objects. "
        + CLOCK + " " + RAMEN,
        CHECK_RAMEN + "\n" + CHECK_CLOCK +
        "\n- the packet is large, clearly supported by the night-kitchen counter and lit from above"
        "\n- no hands or people; the packet is the only vermilion object",
    ),
    "B": (
        ("야식은", "의지 탓일까?"), (RAMEN_REF, CHARACTER_SHEET),
        "Use the second reference for the adult woman's skin tone and oatmeal-beige thin long sleeve. Her one relaxed "
        "hand and connected forearm enter from the middle right edge, cropped at the sleeve with the shoulder and "
        "body off-frame. In profile, her separated fingertips reach leftward and stop above and to the right of one "
        "sealed Jin Ramen packet on the counter, without touching it. Show a readable gap of warm under-cabinet light "
        "between her nearest fingertip and the packet. Five fingers, a natural wrist and one continuous forearm; "
        "ordinary finger overlap is fine. Keep even the packet entirely in the right half. The only vermilion is the packet. "
        + RAMEN,
        CHECK_RAMEN +
        "\n- one reaching hand stops short of the packet, with warm under-cabinet light in the visible gap"
        "\n- a natural wrist and continuous forearm run to the right image edge; shoulder and person are off-frame by design"
        "\n- natural five-finger anatomy, allowing normal occlusion, and no other visible limbs"
        "\n- the packet rests on the counter and is the only vermilion object",
    ),
    "C": (
        ("밤이 되면", "몸이 먼저 배고프다"), (),
        "On the right, a clearly visible round wall clock hangs directly above one warm-cream ceramic rice bowl "
        "resting on a dark counter. See enough of its interior to read it as completely empty. Only the bowl's thin "
        "rim is muted terracotta-vermilion (#C85A32); use soft cream highlights on the bowl and muted blue-grey "
        "on the clock. Give both objects a readable silhouette, keeping the center of the bowl above the lower "
        "right corner. No people, hands, food, utensils or other props. " + CLOCK,
        CHECK_CLOCK +
        "\n- a single empty rice bowl rests below the clock; only its rim is vermilion"
        "\n- no text, letters, numerals, extra props, hands or people",
    ),
}
VARIANTS = {
    "A1": "View from counter height, with a face-on packet in the foreground and the clock high behind it.",
    "A2": "View from a slight high three-quarter angle; show the packet resting flat and the farther clock above it.",
    "B1": "Close side view at counter height; the low, face-up packet and hand are in profile with the gap readable.",
    "B2": "Shallow overhead three-quarter view; show the upper surface of the packet and back of the reaching hand.",
    "C1": "A straight-on composition with a slightly elevated view into the wide rice bowl.",
    "C2": "A subtle three-quarter view with the clock above a compact, deep rice bowl seen from slightly higher up.",
}
NAMES = tuple(VARIANTS)
ATTEMPT_FILES = (".png", ".prompt.txt", ".check.txt", ".log")


def path(name, suffix=".png"):
    return OUT / (name + suffix)


def verdict(name):
    report = path(name, ".check.txt")
    if report.is_file():
        for line in report.read_text(encoding="utf-8").splitlines():
            if line.strip() in {"VERDICT: PASS", "VERDICT: FAIL"}:
                return line.split(":")[1].strip()
    return ""


def check(name, brief):
    for _ in range(2):
        result = subprocess.run(
            [TOOLS / "check-img.sh", path(name), CHECK_FRAME + "\n" + brief],
            capture_output=True, text=True, env=ENV,
        )
        path(name, ".check.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
        if verdict(name):
            break


def draw(name, attempts):
    _, refs, scene, _ = CONCEPTS[name[0]]
    parts = [FRAME, scene, VARIANTS[name], STYLE_NIGHT, NOTEXT]
    if attempts:
        parts.append(
            "Simplify the silhouette and background further. Verify the stated object count, placement, "
            "and fine details at full size before saving."
        )
    prompt = "\n\n".join(parts)
    path(name, ".prompt.txt").write_text(prompt + "\n", encoding="utf-8")
    result = subprocess.run(
        [TOOLS / "gen-ref.sh", ",".join(map(str, refs)), prompt, path(name)],
        capture_output=True, text=True, env=ENV,
    )
    path(name, ".log").write_text(result.stdout + result.stderr, encoding="utf-8")
    return result.returncode == 0 and path(name).is_file()


def job(name):
    attempts = sum(path(f"{name}_try{i}", ".prompt.txt").is_file() for i in range(1, RETRIES + 1))
    _, _, _, brief = CONCEPTS[name[0]]
    while True:
        if not path(name).is_file() and not draw(name, attempts):
            # 생성에 실패하면 검수할 PNG가 없으므로 로그를 남기고 중단한다.
            return name, "FAIL to draw (see .log)", attempts + 1
        result = verdict(name)
        if not result:
            check(name, brief)
            result = verdict(name) or "NO VERDICT"
        if result != "FAIL" or attempts >= RETRIES:
            return name, result, attempts + 1
        attempts += 1
        for suffix in ATTEMPT_FILES:
            source = path(name, suffix)
            if source.is_file():
                source.rename(path(f"{name}_try{attempts}", suffix))


def compose(name):
    lines = CONCEPTS[name[0]][0]
    with Image.open(path(name)) as source:
        image = source.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    x = round(W * 0.045)
    max_width = round(W * 0.45) - x
    probe = ImageFont.truetype(FONT, 100)
    widest = max(probe.getbbox(line)[2] for line in lines)
    size = min(320, int(100 * max_width / widest))
    font = ImageFont.truetype(FONT, size)
    drawing = ImageDraw.Draw(image)
    gap = round(size * 1.19)
    y = round((H - gap) / 2)
    for i, (line, color) in enumerate(zip(lines, (CREAM, YELLOW))):
        drawing.text((x, y + i * gap), line, font=font, fill=color, anchor="lm")
    image.save(path(name, "_text.png"))
    return image


def sheet(drafts, board):
    """큰 시안은 콘셉트별로 한 줄, 목록 크기(320px)는 맨 아래 한 줄에 놓는다."""
    cols, tw, th, pad, band = 2, 1008, 567, 24, 44
    small_w, small_h = 320, 180
    rows = (len(drafts) + cols - 1) // cols
    width = max(cols * (tw + pad) + pad, len(drafts) * (small_w + pad) + pad)
    small_y = pad + rows * (band + th + pad)
    image = Image.new("RGB", (width, small_y + band + small_h + pad), "#10151D")
    drawing = ImageDraw.Draw(image)
    label = ImageFont.truetype(FONT, 24)
    small_gap = (width - len(drafts) * small_w) // (len(drafts) + 1)
    for i, (name, draft) in enumerate(drafts.items()):
        x = pad + (i % cols) * (tw + pad)
        y = pad + (i // cols) * (th + pad + band)
        drawing.text((x, y + 4), name, font=label, fill=CREAM)
        image.paste(draft.resize((tw, th), Image.Resampling.LANCZOS), (x, y + band))
        x = small_gap + i * (small_w + small_gap)
        drawing.text((x, small_y + 4), name, font=label, fill=CREAM)
        image.paste(draft.resize((small_w, small_h), Image.Resampling.LANCZOS), (x, small_y + band))
    board.parent.mkdir(parents=True, exist_ok=True)
    image.save(board, quality=92, subsampling=0)


def main():
    parser = argparse.ArgumentParser(description="먹는마음 2편 썸네일 시안")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("draw").add_argument("names", metavar="A1", nargs="*")
    layout = commands.add_parser("text")
    layout.add_argument("names", metavar="A1", nargs="*")
    layout.add_argument("--board", type=Path)
    args = parser.parse_args()
    names = tuple(dict.fromkeys(args.names)) or NAMES
    unknown = [name for name in names if name not in NAMES]
    if unknown:
        parser.error(f"시안 이름은 {', '.join(NAMES)} 중 하나여야 합니다. 입력값 {', '.join(unknown)}")
    OUT.mkdir(parents=True, exist_ok=True)
    if args.command == "draw":
        passed = True
        with ThreadPoolExecutor(max_workers=3) as executor:
            for name, result, attempts in executor.map(job, names):
                print(f"{name}: {result} ({attempts}회)", flush=True)
                passed = passed and result == "PASS"
        return 0 if passed else 1
    missing = [name for name in names if not path(name).is_file()]
    if missing:
        parser.error(f"먼저 draw 실행이 필요합니다. 그림 없음 {', '.join(missing)}")
    drafts = {name: compose(name) for name in names}
    if args.board:
        sheet(drafts, args.board)
        print(args.board)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
