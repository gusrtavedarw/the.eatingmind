# 먹는마음 2편 「밤에 더 배고픈 건 의지 탓일까?」 샷 그림(3단계, 2026-12-10 합의).
# 기준 그림 9장(S001 S003 S005 S006 S011 S017 S042 S051 S062)을 먼저 그리고, 확인 뒤 나머지 66장을 그린다.
# 1편은 동판화, 2편은 밤빛 과슈로 그린다. 캐릭터 시트와 진라면 포장 사진을 참고하고
# 과감한 구도를 쓴다. 종이 질감은 따로 덧씌우지 않는다.
# 2026-12-13: 저녁상 8장의 메뉴·그릇과 S053·S058의 가방·도시락 비율을 통일한다.
# 2026-12-13 고등어구이로 교체
# 자동 검수에 떨어지면 두 번까지 다시 그려 앞 판을 _try1·_try2로 남긴다.
# 마지막에 비교 화면(compare_1~4.jpg)을 만든다.
# 실행: python3 production/night-hunger/shotlist/gen_shots.py [S001 S003 ...]
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from time import monotonic

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(EP), "soup-popcorn", "storyboard"))
from make_cuts import FULL, OBJ, GEN, ENV, SUB, SUB_BRIEF, CHECK  # noqa: E402

OUT = os.path.join(HERE, "gen")
CHARACTER_SHEET = os.path.join(EP, "style", "character_sheet.png")
RAMEN_REF = os.path.join(EP, "style", "ramen_ref.png")
with open(os.path.join(EP, "storyboard", "review", "shots.json"), encoding="utf-8") as source:
    DATA = json.load(source)
ALL = [shot for sec in DATA["sections"] for scene in sec["scenes"] for shot in scene["shots"]]
INFO = {shot["id"]: shot for shot in ALL}
FRAME = {"화면 가득": FULL, "종이 위 오브제": OBJ}
STYLE_NIGHT = (
    "Style: original matte opaque gouache painting on warm, fine-grained cold-press paper, with soft dry-brush edges "
    "and no dark ink outlines. Restrained night palette: deep slate blue-black (#1F2833), muted blue-grey and teal "
    "shadows (#485E6B), warm cream highlights (#E8DFCE), and one small, localized pool of warm amber lamplight (#D89C4A). "
    "When an accent is specified, use muted terracotta-vermilion (#C85A32) only on the specified subject; "
    "everything else stays within the slate, teal, cream and amber range. Mood: quiet, empathetic, slightly uncanny "
    "late-night stillness, never dramatic or gloomy. Simplified clean shapes with stable, believable perspective. "
    "Hands are softly simplified but anatomically correct and sit inside the warm light. Adults have realistic "
    "proportions. No hatching or cross-hatching, no photographic rendering, no glossy oil-paint look."
)
DAYLIGHT = (
    "This is a daytime scene: keep the same gouache technique and slate-teal family, but lift the values: pale cool "
    "daylight, soft cream light patches and gentle blue-grey shadows; no amber lamp."
)
FRAME_FULL = (
    "Compose the scene to fill the entire 16:9 frame edge to edge: no blank margins, no border, no vignette. "
    "Bold, cinematic camera angles are welcome."
)
FRAME_OBJ = (
    "No full background: the subject is painted as a small soft-edged gouache vignette on plain warm cream paper, "
    "with generous empty paper around it."
)
SUB_FULL = (
    "Keep the accent-colored subject and the key action out of the bottom quarter of the frame (subtitles go there); "
    "floor, furniture and parts of bodies may extend into that strip."
)
SUB_BRIEF_FULL = (
    "\n- the accent-colored subject and the key action are not in the bottom quarter"
    "\n  Apply this placement check only to the accent or action called for by the shot."
)
NO_ACCENT = "This shot has no accent color at all: use only the base palette, with zero vermilion."
NOTEXT = (
    "No text, letters, numbers, logos or labels anywhere. If the scene calls for a Jin Ramen packet, its own "
    "printing is allowed. Keep the '진라면' and Ottogi ('오뚜기') logos, the '맛있게 매운맛!' lettering and the '매운맛' label. "
    "Omit the lower-left certification and award badges, such as Brand Award and NCSI, and all small weight and "
    "labeling text along the bottom of the packet. All other packaging, screens, papers and clocks are blank."
)
PERSON = (
    "The recurring person is the woman in the character sheet reference: same face, shoulder-length black hair, "
    "oatmeal-beige thin long-sleeved T-shirt (warm oatmeal, not grey), dark blue-grey trousers, grey sneakers. "
    "Her face may be visible at medium or far distance, calm and quietly tired, never posed, and no taller than a "
    "third of the frame. Show her whole body or posture when the scene calls for it. Hands are anatomically correct."
)
RAMEN = (
    "Use the Jin Ramen spicy packet's red and yellow design from the reference photo, including the '진라면' logo, "
    "the Ottogi ('오뚜기') logo, the '맛있게 매운맛!' lettering and the '매운맛' label. Omit the small rectangular "
    "certification and award badges at the lower left, such as Brand Award and NCSI, and the small weight and other "
    "labeling text along the bottom. The logo only needs to be readable in a close shot; otherwise the shape and "
    "colors are enough."
)
RAMEN_DEFAULT_SCALE = "Keep the packet at real packet scale, noticeably smaller than a nearby pot or hand."
RAMEN_POT_SCALE_SHOTS = {"S072", "S075", "S083"}
RAMEN_POT_SCALE_CHECK = (
    "\n- the ramen packet and the pot are at realistic relative scale "
    "(packet's long side about two-thirds of the pot's diameter)"
)
RETRIES = 2
PARTS = [
    ("1 생활 속 모순·첫 답", 0, 3),
    ("2 연구 소개·작동 원리", 3, 10),
    ("3 내 경험에 적용", 10, 12),
    ("4 처음 장면·작은 관찰", 12, 15),
]

LAB_SHOTS = {
    "S016", "S017", "S018", "S031", "S032", "S033", "S034", "S035",
    "S088",
}
LAB = (
    "The setting is a sleep laboratory suite of a modest American research hospital from roughly the 1980s to the "
    "2010s. It feels like a small, lived-in studio apartment, not a cell or a hospital ward: a made bed with a "
    "quilt, a small desk with a few books, a chair, a rug, and one warm shaded lamp, softly lit throughout. "
    "There is no window and no clock anywhere, and nothing hangs on the walls. No Korean signs or writing."
)
LAB_VOLUNTEER = (
    "The participant is the same anonymous adult in comfortable grey clothes, with sensors on their head and chest "
    "and thin wires leading to a small recording device beside the bed. Place the sensors and wires only where the "
    "camera can naturally see them."
)
LAB_VOLUNTEER_SHOTS = {"S017", "S018", "S031", "S032", "S034", "S035"}
KITCHEN_SHOTS = {
    "S001", "S002", "S003", "S004", "S005", "S007", "S008", "S014",
    "S060", "S061", "S062", "S063", "S064", "S065", "S066", "S067",
    "S071", "S072", "S073", "S074", "S075", "S077", "S078", "S079", "S080",
    "S083", "S085", "S086", "S087", "S089", "S091", "S092", "S093",
    "S096", "S097",
}
KITCHEN = (
    "This is the same ordinary modern Korean kitchen at night. Its numeral-free wall clock reads eleven, "
    "with the long hand straight up at twelve and the short hand one hour mark counterclockwise from it. "
    "Show only the props visible from the specified framing. It is lit at night only by one small warm under-cabinet light."
)
CHAR_SHOTS = {
    "S003", "S004", "S006", "S007", "S008", "S014", "S042",
    "S043", "S044", "S045", "S051", "S052", "S053", "S055", "S056",
    "S057", "S059", "S060", "S061", "S062", "S063", "S065", "S066",
    "S069", "S073", "S076", "S077", "S078", "S079", "S081", "S082",
    "S083", "S085", "S086", "S087", "S091", "S092",
}
RAMEN_SHOTS = {
    "S001", "S002", "S003", "S004", "S005", "S007", "S008", "S014",
    "S072", "S073", "S075", "S077", "S078", "S079", "S080", "S083",
    "S085", "S086", "S087", "S091", "S092", "S096", "S097",
}
DAY_SHOTS = {
    "S006", "S051", "S052", "S053", "S054", "S058", "S059", "S076",
    "S081", "S082",
}
CHECK_COMMON = (
    "\n- no readable text; if the shot includes a Jin Ramen packet, its own printing is allowed without certification badges"
    "\n- clearly visible hands have exactly five fingers and connect naturally to their arms; accept ordinary "
    "occlusion (including hidden thumbs) and distant or blurred hands; confirm the connection along the visible "
    "arm when framing naturally crops the shoulder"
    "\n- warm amber lamplight is part of the base palette, not an accent color"
    "\n  Expect this light only when the scene calls for it. Daytime shots use daylight."
)
DINNER_SHOTS = {"S011", "S042", "S043", "S044", "S045", "S056", "S057", "S081"}
BAG_SHOTS = {"S053", "S058"}
DINNER = (
    "Each place setting is one ordinary Korean home meal in plain warm-ivory ceramics: one deep bowl of white "
    "steamed rice, one deep bowl of tan doenjang soup with a few tofu cubes and scallions, and exactly four side-dish "
    "plates. Three are small shallow round plates: folded napa cabbage kimchi leaves in quiet dusty red-brown, "
    "thick pale golden spiral slices of gyeran-mari rolled omelet, and tangled dark green seasoned spinach. The "
    "fourth is one long, narrow rectangular ivory fish plate with square corners, holding one skin-on grilled "
    "tail-end portion of mackerel. Its golden-browned skin retains distinct wavy dark blue-grey mackerel stripes. "
    "Give the fish portion a broad cut end and a clear taper to the smaller tail end so it reads even from far "
    "away. Set the fish skin-side up and show the long plate and fish silhouette clearly. One pair of flat "
    "stainless-steel chopsticks and one stainless-steel spoon per setting. The kimchi is a muted food color, never "
    "a bright vermilion accent. Keep all six dishes distinguishable in the specified perspective."
)
DINNER_LAYOUT = (
    "From the diner's side, the rice is to the left of the soup, with the spoon and chopsticks beside the bowls. "
    "Farther across the table are the four side-dish plates in a loose arc: kimchi, omelet, mackerel, then spinach "
    "from the diner's left to right. Use the same six vessels and spatial relationships from every camera angle; "
    "the rice bowl may move as the action requires."
)
DINNER_CHECK = (
    "one rice bowl, one doenjang soup bowl, three small separate round plates with napa cabbage kimchi, rolled "
    "omelet and seasoned spinach, and one long rectangular plate with a single identifiable grilled mackerel "
    "portion (browned striped skin and tapered tail end), plus one steel spoon and one pair of metal chopsticks "
    "per setting; kimchi is muted and does not read as a vermilion accent"
)
BAG = (
    "Use the exact compact bag from S054 and S059: a wide, low, soft blue-grey canvas zip bag that rests on the "
    "floor, with a horizontal oval zip opening and two short flat webbing loop handles. The closed oval lunchbox "
    "has a cream base, one cream latch and a terracotta lid. It is about the size of two adult palms side by side "
    "and fills about 80–90 percent of the bag opening along its long axis, with only a narrow fabric margin."
)
BAG_CHECK = (
    "a wide, low blue-grey canvas bag with a zipper and two short loop handles, holding a closed oval cream "
    "lunchbox with a terracotta lid and only a narrow fit margin where visible"
)

# 샷: (shots.json의 ref, pic을 옮긴 영어 장면, 영어 검수 기준).
SHOTS = {
    # 생활 속 모순
    "S001": (
        [],
        "Scene: a high, steep overhead view from the ceiling corner down into the dark kitchen at night, almost like "
        "looking into a model room. One small under-cabinet light makes a single warm amber pool on the worktop; "
        "everything else sinks into slate-blue darkness. The numeral-free wall clock on the upper wall reads eleven. "
        "A cup with a damp toothbrush stands at the end of the sink. On the open shelf above the worktop lies one "
        "Jin Ramen spicy packet, the only warm red in the room. Nobody is in the kitchen: no person, no hands, no arms, "
        "no figure anywhere. Keep the bottom quarter as dark floor.",
        "- steep high-angle view from a ceiling corner down into a night kitchen\n"
        "- absolutely no people, hands, arms or body parts\n"
        "- one amber under-cabinet light pool on the worktop\n"
        "- numeral-free wall clock at eleven (minute hand straight up, hour hand one mark left)\n"
        "- a toothbrush cup at the sink and one red Jin Ramen packet on the shelf",
    ),
    "S002": (
        ["S003"],
        "Scene: an extreme close-up facing the shelf in the reference kitchen. The folded top edge of the Jin Ramen "
        "spicy packet is sharp and off centre, with a diagonal seam in the tiles falling out of focus behind it. "
        "Only the packet has terracotta red. No hands or people.",
        "- extreme close-up of the folded packet edge on the shelf\n"
        "- a diagonal tile seam fades behind it\n"
        "- no hands or people",
    ),
    "S003": (
        ["S001"],
        "Scene: a bold point of view from inside the open shelf of the same kitchen as the FIRST reference image, "
        "looking out. In the near foreground, large and sharp, the Jin Ramen spicy packet is being lifted off the shelf "
        "by the woman's right hand; her fingertips pinch its top edge and crinkle it. Behind it, at medium distance "
        "and slightly soft, she stands under the warm under-cabinet light, upper body visible, eyes lowered to the "
        "packet, quietly tired. The clock is out of frame.",
        "- view from inside the shelf looking out, packet large in the foreground\n"
        "- exactly one right hand pinching the top edge of the packet\n"
        "- the woman at medium distance behind, eyes lowered",
    ),
    "S004": (
        ["S003"],
        "Scene: a waist-height side view from the far end of the worktop. The woman leans forward slightly as she "
        "sets the small Jin Ramen spicy packet down. One packet edge touches the counter, with her right fingertips "
        "just clear of the near edge she has released. Only the packet has terracotta red.",
        "- waist-height side view of the woman leaning in\n"
        "- packet rests against the worktop and her right fingertips have just cleared it",
    ),
    "S005": (
        ["S001"],
        "Scene: a high overhead view of the worktop beside the sink of the same "
        "kitchen as the FIRST reference image. A round pot sits slightly above centre; a thin stream from the faucet "
        "falls into it and the water inside spreads in clear concentric rings under the amber light. Beside the pot, "
        "in the far corner of the worktop, lies the unopened Jin Ramen spicy packet at true real-world scale (about "
        "half the pot's diameter, much smaller than the pot), partly cut off by the frame edge. The rippling water "
        "in the pot is clearly the main subject. Leave clean empty space above the water surface where steam could "
        "later rise. No people or hands.",
        "- high overhead view, straight down or slightly oblique, onto the worktop\n"
        "- one round pot with a faucet stream hitting the water and concentric ripples\n"
        "- the ramen packet is clearly smaller than the pot and partly cut off by the frame edge\n"
        "- no people or hands",
    ),
    "S006": (
        [],
        "Scene: a high overhead view of a small bright apartment entryway in the morning. The woman "
        "crouches on the low threshold, seen from above (top of her head, shoulders and back), tying the "
        "laces of a grey sneaker with both hands; the other grey sneaker sits beside her. A long rectangle of morning "
        "sunlight stretches diagonally across the floor from the half-open front door. No clock.",
        "- high overhead view, straight down or slightly oblique, of an entryway\n"
        "- the woman crouching, seen from above, tying a grey sneaker with exactly two hands\n"
        "- long diagonal patch of morning sunlight on the floor\n"
        "- bright daytime palette",
    ),
    "S007": (
        ["S003"],
        "Scene: from just inside the sink, look out across its rim toward the pot and the woman leaning slightly "
        "into view. The tap is off, and the raised far half of the water surface shows a few residual ripples. Her "
        "hand approaches the edge of the small Jin Ramen spicy packet beside the pot. Only the packet has "
        "terracotta red.",
        "- view out from inside the sink\n"
        "- tap off and a few ripples visible in the water\n"
        "- a hand approaching the small packet beside the pot",
    ),
    "S008": (
        ["S003"],
        "Scene: a wide side view from the far end of the kitchen. The woman's standing posture is still under the "
        "cabinet light, her right hand planted on the worktop. Beyond the pot handle the small Jin Ramen spicy "
        "packet catches the light along its creases. Only the packet has terracotta red.",
        "- wide side view with the woman standing still at the worktop\n"
        "- her right hand rests on the counter in front of the packet\n"
        "- folds visible beyond the pot handle",
    ),
    # 실험과 발견 · 첫 답
    "S011": (
        ["S042"],
        "Subject: high overhead vignette on cream paper. Two identical meal settings sit side by side, each with the "
        "same six dishes filled with equal portions. Thin shadows from a morning window "
        "frame cross the left setting. A round shadow from an evening lamp falls across the right setting. Keep the top "
        "of the paper empty for a year added in editing. Make both small vignettes, including the window and lamp "
        "shadows, slightly smaller and higher than in the original. Feather the shadows fully back to plain paper "
        "by 60 percent of the frame height. The whole bottom 40 percent is uninterrupted blank cream paper.",
        "- high overhead view, straight down or slightly oblique\n"
        "- two matching meal settings with the same dishes and visibly equal portions\n"
        "- linear window-frame shadows on the left and a round lamp shadow on the right\n"
        "- the upper margin stays blank\n"
        "- no hands or people",
    ),
    "S012": (
        ["S011"],
        "Scene: look straight down onto one rice bowl on an otherwise bare evening table. A small crescent of rice "
        "clings to one side, leaving most of the bowl empty. Place the single bowl above the frame centre in a soft "
        "pool of evening lamplight, with room for the light to shift. No side dishes, other place settings or people.",
        "- direct overhead view of one almost empty rice bowl in evening lamplight\n"
        "- not two meal settings side by side\n"
        "- no side dishes or people",
    ),
    "S013": (
        ["S011"],
        "Subject: a single empty ceramic rice bowl seen obliquely from low at the side on plain cream paper. "
        "A low evening light makes the bowl cast an exaggerated blue-grey shadow several times its size, suggesting "
        "stronger hunger. Only the bowl's thin rim is terracotta. Keep the paper bare around the object and shadow.",
        "- one low-angle ceramic bowl and its long shadow on bare cream paper\n"
        "- no table setting, side dishes or second bowl\n"
        "- terracotta only on the bowl's thin rim",
    ),
    "S014": (
        ["S001"],
        "Scene: from high in the doorway behind the woman, look diagonally down at her dark silhouette against the "
        "lit worktop. She stands upright with her back toward us, holding the sealed Jin Ramen spicy packet close "
        "to one side of her chest, clearly off the worktop. Her other arm hangs at her side. A pot sits on the unlit "
        "burner. Only the packet has terracotta red.",
        "- high rear silhouette against the under-cabinet light\n"
        "- she holds the packet close to her chest, with neither hand resting on or reaching toward the worktop\n"
        "- pot on an unlit burner",
    ),
    # 실험과 발견 · 연구 소개와 일정
    "S015": (
        ["S011"],
        "Subject: a close oblique vignette of a plain metal clip holding a blank experiment record sheet, placed "
        "high on the right. The edge of the dark desk comes in as a short diagonal below the sheet; a cropped curve "
        "from the preceding evening meal plate is all that remains on the left.",
        "- close focus on a plain clip and blank record sheet angle\n"
        "- partial curve from the evening plate at left\n"
        "- no people",
    ),
    "S016": (
        ["S017"],
        "Scene: view from rug level just beyond the foot of the quilted bed, looking up toward the little desk in "
        "the reference sleep suite. One shaded lamp lights a corner of the desk and softly brings out the bed and "
        "furniture. Let the light feather across a small open area. The room is empty.",
        "- low view past the foot of the quilted bed\n"
        "- one softly glowing shaded lamp on the desk\n"
        "- no people",
    ),
    "S017": (
        [],
        "Scene: a wide view from one corner of the sleep laboratory suite, slightly above eye level. The anonymous "
        "volunteer sits on the edge of the bed reading a book, with sensors on the head and chest; thin wires run "
        "to a small recording device on a cart beside the bed. The desk, chair, rug and the warm shaded lamp make "
        "the room feel lived-in. Bare walls: no window, no clock, nothing hanging.",
        "- a lived-in small room with bed, desk, chair, rug and one shaded lamp\n"
        "- one volunteer sitting on the bed reading, with sensors on head and chest and wires to a small device\n"
        "- no window and no clock anywhere\n"
        "- the room does not look like a cell or a prison",
    ),
    "S018": (
        ["S017"],
        "Scene: directly overhead above the desk in the reference suite. A blank paper response sheet rests at one "
        "end. The volunteer's grey-sleeved right wrist enters from below, with the back of the relaxed, palm-down "
        "right hand facing the camera. The four fingers point up the frame and the clearly visible thumb opens to "
        "screen left. Hold the opposite half of the tabletop open and quiet.",
        "- direct overhead view of the desk\n"
        "- blank response sheet and one resting grey-sleeved hand\n"
        "- the hand on the desk is clearly a right hand, anatomically correct (thumb on the correct side)\n"
        "- opposite half of the desk largely empty",
    ),
    # 실험과 발견 · 참가자와 응답
    "S031": (
        ["S017"],
        "Scene: from the floor under the little desk in the reference suite, look out between the foreground chair "
        "legs. The volunteer in grey pulls the chair toward the desk, with one hand visible over its edge. The rug "
        "marks where the chair legs land.",
        "- floor-level view from under the desk\n"
        "- the grey-clad participant draws in a chair\n"
        "- chair legs meet the edge of the rug",
    ),
    "S032": (
        ["S017"],
        "Scene: close at paper level, looking diagonally along the tick marks on a response sheet in the reference "
        "suite. The volunteer's grey-sleeved right hand enters from the right edge, holding the pen in a natural "
        "tripod grip to mark one spot. The rest of the page lies flat and the left hand stays out of frame. Only "
        "the chosen dot is terracotta; the scale has no numerals.",
        "- paper-level close-up of a pen marking the response sheet\n"
        "- only one hand (the right hand holding the pen) is visible; no left hand\n"
        "- unnumbered ticks and one terracotta response dot",
    ),
    "S033": (
        ["S017"],
        "Subject: a direct overhead vignette of the corner of the analysis desk, with a small calculator and a "
        "set-down pen forming one diagonal. The calculator's buttons and display are blank. Keep cream paper open "
        "beside it for the later participant-count label.",
        "- direct overhead vignette of a plain calculator and a pen\n"
        "- no readable markings\n"
        "- open paper beside the objects",
    ),
    # 실험과 발견 · 생체 시각
    "S034": (
        ["S017"],
        "Scene: from within the knee space at the side of the desk, look diagonally up past its lip. An empty cup "
        "sits on the near corner. Beyond it, the grey-clad volunteer is seen at medium distance, turning their head "
        "so their shoulder cuts across the lamplight.",
        "- view from within the desk knee space\n"
        "- empty cup on the near corner\n"
        "- one grey-clad volunteer beyond it with head turned",
    ),
    "S035": (
        ["S017"],
        "Scene: from a high position behind the volunteer, look down across their grey shoulder as they lift the "
        "blank response sheet with both hands into the edge of the lamp's glow. Keep the broad, bare wall visible "
        "beyond the sheet.",
        "- high over-shoulder view with both hands holding a blank response sheet\n"
        "- soft light on the paper edge and a bare wall behind",
    ),
    "S036": (
        [],
        "Subject: a wide horizontal diagram on cream paper. One gently undulating blue-grey core-temperature curve "
        "spans the upper paper above a long, unlabelled row of small tick marks. A single tiny terracotta dot marks "
        "where to begin reading the curve.",
        "- one gently undulating curve across the upper paper\n"
        "- bare horizontal ticks below\n"
        "- one terracotta reading point",
    ),
    "S037": (
        ["S036"],
        "Subject: a tight graphic enlargement of one section of the preceding curve. A fine vertical rule drops "
        "from one terracotta point on the curve to a tick on the lower axis, both occupying only the upper paper. "
        "Leave room underneath for a later label.",
        "- enlarged section of one curve\n"
        "- a single thin vertical rule joins the marked point to the tick below\n"
        "- point alone is terracotta",
    ),
    # 실험과 발견 · 결과
    "S042": (
        [],
        "Scene: a high overhead view of an evening dinner table in an ordinary Korean home. The woman sits "
        "at the table, seen from above (top of her head, shoulders and forearms). Her full meal sits in front of "
        "her, with the metal utensils laid diagonally. Her right hand rests "
        "loosely open, palm up, beside the plates; her left hand rests on the table edge. Soft warm evening home light.",
        "- high overhead view, straight down or slightly oblique, of a dinner table\n"
        "- the woman seen from above, exactly two hands visible, the right one open palm up\n"
        "- diagonal metal chopsticks and spoon",
    ),
    "S043": (
        ["S042"],
        "Scene: a low view across the dinner table from just beneath its near lip. The silverware and bowls form "
        "shallow foreground layers; at the far end the woman rests one arm comfortably along the table. Crop above "
        "her shoulder so the face is outside the frame. Spread the dishes laterally in those layers so the rims "
        "and a little of the food on each shallow plate can be seen from this low angle.",
        "- very low view across layered tableware\n"
        "- one relaxed arm on the far end of the table\n"
        "- face outside the frame",
    ),
    "S044": (
        ["S042"],
        "Scene: a wide side view from beside the dark window, with the dark glass on one side and warm room light "
        "on the other. At the table's end the seated woman is small in the frame; her sleeve and resting knuckles "
        "catch the light. Leave a dark patch of glass for a soft reflection. The hanging lamp also lights the six "
        "dishes clearly enough to distinguish them even at this distance.",
        "- wide side view with a dark window and warm room light\n"
        "- a seated woman with the back of her resting hand visible at the table end",
    ),
    "S045": (
        ["S042"],
        "Scene: from high behind her, angle down across the chair drawn slightly back from the table. The woman's "
        "lowered hand settles loosely on her lap. A single folded cloth stays visible on the edge of the tabletop.",
        "- steep high angle over the pulled-back chair\n"
        "- relaxed hand on a lap\n"
        "- folded cloth at the table edge",
    ),
    # 작동 원리 · 해석 범위
    "S048": (
        ["S042"],
        "Scene: a deep wide view from well back across the kitchen threshold into the dining room. At the far table "
        "one empty bowl sits below the light and a chair has been pushed back. Keep both above the foreground "
        "floor. Only the bowl's thin rim is terracotta.",
        "- deep wide view through the threshold\n"
        "- one empty bowl and a chair pushed back\n"
        "- only the bowl rim is terracotta",
    ),
    "S049": (
        ["S042"],
        "Scene: a close view from the empty seat, just over the tabletop. The thin rim of the bowl is seen in "
        "profile with the set-down spoon and a faint circular mark beside it. Leave the rest of the empty place "
        "soft. Only the bowl rim is terracotta; no person is visible.",
        "- close view from the empty place setting\n"
        "- bowl, spoon and faint circular mark\n"
        "- only the thin bowl rim is terracotta",
    ),
    "S050": (
        ["S042"],
        "Scene: a steep view diagonally down into the dining room from high beside the dusk-dark window. A sliver "
        "of the window frame leads toward the single bowl in the pool of light on the table. Only the bowl's thin "
        "rim is terracotta.",
        "- steep view from beside the darkened window\n"
        "- one bowl in a pool of table light\n"
        "- only its thin rim is terracotta",
    ),
    # 내 경험에 적용 · 도시락
    "S051": (
        [],
        "Scene: a low worm's-eye view from the floor under an office desk at midday. In the foreground, a work bag "
        "on the floor gapes open; inside sits a closed oval lunchbox with a terracotta lid, latch shut, and the woman's "
        "right hand reaches down to touch the edge of its lid. Above and behind, the woman is visible in profile "
        "sitting at the desk, her face turned up toward a glowing blank monitor. Cool office daylight.",
        "- low view from the floor under an office desk\n"
        "- an open bag containing a closed oval lunchbox with a terracotta lid\n"
        "- exactly one right hand touching the lid edge\n"
        "- the woman in profile at the desk above, monitor screen blank",
    ),
    "S052": (
        ["S051"],
        "Scene: steeply from above the desk corner, show the blank-faced phone on the desk and the open bag just "
        "beyond its edge in the same view. The woman's hand changes course from the bag toward the phone. Leave a "
        "little space around the phone for it to buzz. Only the visible lunchbox lid corner is terracotta.",
        "- steep view that shows the blank phone and open bag at once\n"
        "- hand turns toward the phone\n"
        "- terracotta lunchbox lid corner visible in the bag",
    ),
    "S053": (
        ["S051", "S054", "S059"],
        "Scene: a wide side view between desks in cool office daylight. The woman leans toward a monitor showing a "
        "stack of blank horizontal email rows without writing or icons. The phone lies face down. The open bag is "
        "prominent on the floor beside the near end of her desk, between her chair and the nearest desk pedestal, "
        "at about the same depth as her shoes and knees. Match its substantial scale beside the woman in S051: "
        "the open rim and raised short rear handle reach close to her seated knee height; the body is wider than "
        "it is tall. The low front lip shows the oval terracotta lunchbox lid with a narrow gap to the open zipper "
        "around it. One short loop rests against the near side, and one arches above the far lip. Keep the entire "
        "terracotta lid above the lower quarter. Leave room for another blank row on the display.",
        "- wide office side view\n"
        "- monitor with blank rows and no readable content\n"
        "- upside-down phone on the desk\n"
        "- prominent bag on the floor by the near end of the desk, with the opening and back handle near her "
        "seated knee height, and a terracotta lid that fills most of the visible opening",
    ),
    "S054": (
        ["S051"],
        "Scene: a floor-level view beside the empty colleague's chair caster looking up under the desk. A low band "
        "of late daylight crosses the floor to reach the open bag. The oval lunchbox has stayed inside with its "
        "latch closed. Only its lid is terracotta; the chair is turned away.",
        "- low angle with the turned empty chair in the foreground\n"
        "- low window light across the floor\n"
        "- latched lunchbox still inside the open bag",
    ),
    "S055": (
        ["S006", "S051"],
        "Scene: from just inside the mouth of the bag, look up toward the home threshold as one side of the bag "
        "lands first on the floor. The terracotta lunchbox lid is partly visible in the near interior and the woman "
        "lowering the strap from her shoulder appears beyond. The apartment is in soft evening light.",
        "- view from inside a bag mouth tipping down at the threshold\n"
        "- woman lowering the strap\n"
        "- terracotta lid visible inside",
    ),
    "S056": (
        ["S042"],
        "Scene: a medium-wide diagonal view from beyond the corner of the dinner table. The woman leans in and "
        "draws the rice bowl toward her by its rim. The filled side-dish plates remain slightly out of line around "
        "it. Keep her fingertips and the entire rim above the lower subtitle strip. Only the rice bowl rim is terracotta.",
        "- medium-wide diagonal view with a forward lean and a hand drawing the rice bowl in\n"
        "- filled dishes loosely arranged\n"
        "- accent confined to rice bowl rim",
    ),
    "S057": (
        ["S042"],
        "Scene: an extreme close-up of a single grain of rice stuck to the rim after dinner. The bowls and dishes "
        "around it are untidy and soft, with the woman's loose hand resting on the far table edge. Only the thin "
        "rice bowl rim is terracotta. Let the rice bowl curve across the foreground, with the four small plates "
        "and the soup bowl staggered across the visible tabletop behind it. Keep their silhouettes separate. "
        "The one rice grain is a smooth translucent elongated kernel without internal divisions, small in the frame "
        "even at this close distance.",
        "- one visible grain on the rice bowl rim in close-up\n"
        "- used dishes around it and a relaxed hand behind\n"
        "- terracotta rim only",
    ),
    "S058": (
        ["S054", "S059"],
        "Scene: steeply down into the space beneath the desk from beside the afternoon office window. The bag "
        "handles cast slender shadows across the oval lunchbox with its latch closed. The box lies flat inside the "
        "bag, almost filling the opening. Leave part of the lid clear for the shadow to shift. Only its lid is terracotta.",
        "- steep diagonal window-side view under the desk\n"
        "- bag handle shadows across the latched oval lid\n"
        "- the two-palm-size lunchbox occupies most of the bag opening\n"
        "- lid alone is terracotta",
    ),
    "S059": (
        ["S051"],
        "Scene: straight down onto the closed oval lunchbox at the office. Frame the lid high in the frame, tilted "
        "slightly clockwise, with the woman's hand entering from screen right to grip the three o'clock edge and "
        "her wrist level with the top of the oval. The latch stays closed. Only the lid is terracotta.",
        "- straight overhead view of the latched oval lunchbox\n"
        "- hand enters from frame right to hold the three o'clock edge\n"
        "- oval is high in the frame",
    ),
    # 내 경험에 적용 · 배 한 알
    "S060": (
        ["S001", "S059"],
        "Scene: from a steep oblique angle behind the sink, see a washed empty oval plate and the woman's hand on "
        "its three o'clock rim. Align the visible oval crown and entering right wrist to their screen positions in "
        "the second reference, the lunchbox shot. Below the plate the sink is wet, and the cleared surface beside "
        "it keeps a faint dish ring.",
        "- steep oblique angle on an empty washed oval plate above a visibly wet sink\n"
        "- hand enters at frame right and holds the three o'clock rim\n"
        "- faint dish ring on the cleared surface",
    ),
    "S061": (
        ["S001", "S060"],
        "Scene: look out from inside the dish rack through the thin slots between plates. The wet oval plate enters "
        "on a slant toward its slot and the woman's fingertips release its edge. Leave a clear gap just below the "
        "rim for a droplet to fall.",
        "- view from between dishes inside the drying rack\n"
        "- the wet oblique plate is being released into place\n"
        "- small space for a falling drop",
    ),
    "S062": (
        ["S001"],
        "Scene: an extreme low angle at worktop level in the same kitchen as the FIRST reference image at night. "
        "In the foreground, large and in focus, one whole Korean pear (big, round, slightly flattened, golden-russet "
        "skin with fine speckles, short stem) sits on the worktop, wrapped halfway in a white foam-net sleeve, with "
        "small drying water marks around it. Far behind, soft and out of focus, the woman stands still under the warm "
        "light, looking toward it. The pear is the single warm focal point in its natural golden-russet color, not red.",
        "- worktop-level view with one large Korean pear in the foreground\n"
        "- the pear is golden-russet with a white foam-net sleeve and reads clearly as a pear, not an apple\n"
        "- the woman far behind, out of focus",
    ),
    "S063": (
        ["S062"],
        "Scene: a straight overhead view of the cutting board on the reference pear's worktop. One of the woman's "
        "hands steadies the round Korean pear and the other lowers the knife, dividing off one slice. The flesh "
        "remains pale, with a faint terracotta tint confined to the freshly cut patch at the tip of the knife.",
        "- directly overhead cutting view\n"
        "- one hand steadies the pear and the other grips the knife\n"
        "- the blade divides off one piece",
    ),
    "S064": (
        ["S062", "S063"],
        "Scene: an extreme side macro of the separated Korean pear slice, just at board level. One bead of juice "
        "catches a muted terracotta reflection on the pale cut surface; the knife lies soft and flat on the board "
        "behind it. Keep the nearby background quiet so a bead can form.",
        "- extreme close-up of a juice bead on the cut face of a pear slice\n"
        "- knife set down in soft focus behind\n"
        "- terracotta confined to the bead's small reflection",
    ),
    "S065": (
        ["S062"],
        "Scene: steeply down from over the woman's shoulder at the sink. One of her two freshly washed hands rests "
        "on a dry cloth and the other hangs beside the sink. At the far end of the worktop a tiny corner of the cut "
        "pear shows, with a faint terracotta tint only on its exposed flesh.",
        "- steep high over-shoulder view at the sink\n"
        "- one hand pauses on a dry cloth\n"
        "- a tiny cut edge of pear at the far end of the counter",
    ),
    "S066": (
        ["S062"],
        "Scene: a low view from just behind the cut pear slice at worktop level. Across the pale cut face, the "
        "woman's approaching fingertips leave a narrow gap before contact. The wet sink trails away behind her "
        "hand. A faint terracotta tint appears only on the cut face. Keep the shelf empty.",
        "- low reverse angle from behind the pear\n"
        "- a visible gap between the fingertips and the slice\n"
        "- traces of water in the sink behind\n"
        "- terracotta appears only on the pear flesh, with the shelf empty",
    ),
    "S067": (
        ["S062"],
        "Scene: a wide view from the side of the open kitchen door. The back of a dining chair shows through the "
        "doorway, and the wiped counter reaches across the foreground. A small cut pear piece sits alone at its far "
        "end. A faint terracotta tint appears only on the cut face. Keep the shelf empty.",
        "- wide side view with the open doorway and a dining chair beyond\n"
        "- single cut pear piece at the end of the wiped counter\n"
        "- terracotta appears only on the pear flesh, with the shelf empty",
    ),
    "S068": (
        ["S059", "S060"],
        "Scene: split the full frame into two equal views directly overhead. The left shows the closed oval "
        "lunchbox with its latch, and the right an oval plate still wet from washing. Match their size, vertical "
        "placement and orientation. Only the lunchbox lid is terracotta. No hands or people.",
        "- straight-down matched pair of equal-sided views\n"
        "- closed latch on the left and water marks on the plate at right\n"
        "- accent on the lunchbox lid only\n"
        "- no hands or people",
    ),
    "S069": (
        ["S042"],
        "Scene: close at the table corner, with the fold of the cloth and the woman's two hands in the near field "
        "as she sets it down. A faint water trail runs away from her across the tabletop toward the soft outline of "
        "the empty chair.",
        "- close table-corner view with both hands placing one folded cloth\n"
        "- faint water trail leads diagonally toward the far chair",
    ),
    "S070": (
        ["S042"],
        "Scene: a wide view back from the opposite dining-room wall, with the wiped table at one side and the "
        "kitchen worktop at the other. Hold the narrow pocket of empty space between them; a faint strip of evening "
        "light pools at its end. The room is empty.",
        "- wide view of the clean table and kitchen worktop with a small empty gap between them\n"
        "- faint light at its far end\n"
        "- no people",
    ),
    # 처음 장면을 다시 보기
    "S071": (
        ["S001"],
        "Scene: tilt sharply up from close below the side wall of the reference kitchen. The unnumbered clock reads "
        "eleven; its thin seconds hand stays distinct from the hour and minute hands. The open shelf just below "
        "shows the empty spot where the packet lay. No people.",
        "- steep upward look at an unnumbered clock reading eleven\n"
        "- shelf spot immediately below is empty",
    ),
    "S072": (
        ["S001", "S005"],
        "Scene: look steeply and diagonally down from behind the closed faucet. Below it a small, single-serving "
        "pot about 18 cm across holds still water with a clear reflection. At the same depth beside the pot lies "
        "the plump, unopened Jin Ramen spicy packet with its familiar folds. Keep the long edge horizontal. "
        "The pot rim spans about 33 percent of the frame width, excluding handles, and the packet spans about "
        "22 percent. One and a half packet lengths fit across the pot rim. Use the references for appearance, "
        "independent of their prop sizes. Only the packet has terracotta red.",
        "- steep view behind a turned-off faucet\n"
        "- small single-serving pot with still water\n"
        "- a plump, unopened packet with folds beside the pot" + RAMEN_POT_SCALE_CHECK,
    ),
    "S073": (
        ["S003"],
        "Scene: a true top-down view onto the worktop. The woman's right index finger comes in from one side to "
        "press the edge of the small Jin Ramen spicy packet. Its fine creases converge at the fold from the shelf. "
        "Only the packet has terracotta red.",
        "- direct overhead view\n"
        "- one right index finger pressing the packet's edge\n"
        "- creases converge at the existing fold",
    ),
    "S074": (
        ["S003"],
        "Scene: a sideways view from the sink across an amber strip on the counter. The small angular shadow of a "
        "packet meets the tips of a right-hand shadow, both at rest after a rustle. Place their sources just beyond "
        "the upper edge so only shadows fall in the frame. Keep a clear patch of counter around them.",
        "- only the packet and right-hand shadows visible on the lit worktop\n"
        "- the fingertip shadow is still",
    ),
    "S075": (
        ["S001", "S005"],
        "Scene: look down obliquely at the worktop, which fills the frame. Centre a small, 18 cm single-serving pot "
        "and its quiet water reflection. On the same worktop at the upper-right corner, the very tip of a folded, "
        "factory-sealed Jin Ramen spicy packet peeks in. Almost all of the plump packet is beyond the right edge; "
        "show just the tiny crimped tip, with no logo in frame. The full packet's long side would be about two-thirds "
        "of the pot's diameter. No shelves or wall in view. Only the packet tip has terracotta red.",
        "- the small pot rim and water surface are the main subjects\n"
        "- only the sealed tip of the packet enters at the upper-right edge, resting on the same worktop as the pot"
        + RAMEN_POT_SCALE_CHECK
        + "; judge the scale from the visible corner and implied full packet",
    ),
    "S076": (
        ["S006"],
        "Scene: look into the morning entryway through the narrow gap between the half-open door and its frame. The "
        "woman's grey sneakers are tied below; show her rising from the crouch and moving her hand toward the "
        "handle. Keep her at medium distance and the pale side light soft.",
        "- view through a narrow doorway gap\n"
        "- tied grey sneakers and the woman straightening with a hand moving to the handle\n"
        "- cool morning light",
    ),
    "S077": (
        ["S001"],
        "Scene: a wide view from well back in the kitchen doorway, showing the woman small and from behind with her "
        "shoulders slightly dropped as she stands before the counter. The wall clock, toothbrush cup, water-filled "
        "pot and small Jin Ramen spicy packet are visible around her. Only the packet has terracotta red.",
        "- wide back view of the woman at the worktop\n"
        "- clock, toothbrush cup, water-filled pot and small packet all visible",
    ),
    "S078": (
        ["S003"],
        "Scene: looking obliquely up from just below the counter lip, see the woman lean toward it with her right "
        "hand planted on the edge. Her face is turned aside in soft shadow, at medium distance. Only the terracotta "
        "corner of the Jin Ramen spicy packet peeks out behind the toothbrush cup.",
        "- low oblique angle\n"
        "- the woman rests her right hand on the counter, face in shadow\n"
        "- one packet corner beyond the toothbrush cup",
    ),
    "S079": (
        ["S001"],
        "Scene: a deep, steep diagonal from the upper corner of the open entryway, looking down past a pair of grey "
        "sneakers into the far kitchen. The woman is a small back-facing figure at the counter, with the pot and a "
        "tiny Jin Ramen spicy packet beside her. Only the distant packet has terracotta red.",
        "- deep high angle connecting nearby grey sneakers to the far kitchen\n"
        "- small back-facing woman at the counter\n"
        "- pot and small packet beside her",
    ),
    "S080": (
        ["S001"],
        "Scene: the standing woman's eye-level point of view across the worktop to the unnumbered clock, square on "
        "and reading eleven. Frame the pot handle and one Jin Ramen spicy packet corner at mid-height below the "
        "clock so both remain above the subtitle strip. Only that corner shows terracotta red.",
        "- eye-level view of a numeral-free clock at eleven with the pot handle and packet corner in the same frame\n"
        "- no visible person",
    ),
    "S081": (
        ["S042"],
        "Scene: a true 90-degree top-down view of the same dinner table, with the camera perpendicular to the "
        "tabletop. Show round bowl rims from directly above and no prominent side walls. One diagonal band of the "
        "last pale daylight crosses the rice bowl and metal chopsticks. The woman's oatmeal sleeve and relaxed "
        "hand enter from the top toward the bowl; any sliver of the torso is seen from directly above and mostly "
        "cropped off. No warm lamp is visible.",
        "- direct overhead view of rice bowl and chopsticks in a slant of fading daylight\n"
        "- sleeve reaches toward the bowl",
    ),
    "S082": (
        ["S006"],
        "Scene: a ground-level upward view just outside the open morning door. One grey sneaker on the woman's foot "
        "is just clearing the low threshold. Leave a sliver of pale light around the tied lace ends settling across "
        "the top of the shoe. Only her lower legs are in frame.",
        "- very low view from outside the open entry\n"
        "- a grey sneaker just clears the threshold with tied laces visible\n"
        "- pale morning light",
    ),
    "S083": (
        ["S003"],
        "Scene: a high diagonal view down onto an 18 cm single-serving pot and one noticeably smaller, sealed "
        "Jin Ramen spicy packet side by side at the same depth. The pot rim, without handles, spans three equal "
        "units across; the packet's horizontal long edge spans only the first two of those units. Keep the "
        "wrapper plump and leave ample bare counter around it, with its printing secondary. From below, the "
        "woman reaches toward it with her palm-down left hand, fingers aiming up the frame, thumb to screen "
        "right. A narrow lit gap separates the fingertips from the packet. Only the packet has terracotta red.",
        "- high diagonal close-up with a distinct gap between fingertips and the sealed packet\n"
        "- the reaching hand is clearly a left hand, anatomically correct\n"
        "- the packet looks full and unopened, not flat or empty" + RAMEN_POT_SCALE_CHECK,
    ),
    "S085": (
        ["S001"],
        "Scene: a wide diagonal from the dining-table corner, leaving room around the woman as she lowers her hand "
        "to the worktop. The closed faucet and pot line up beside her. Her hand is still short of the small sealed "
        "Jin Ramen spicy packet. Only the packet has terracotta red.",
        "- wide diagonal from the dining table\n"
        "- pot and closed faucet along the counter\n"
        "- the woman's descending hand stays short of the sealed packet",
    ),
    "S086": (
        ["S003"],
        "Scene: look along the worktop through the opening in the pot handle. In that small frame the woman's "
        "loosely bent fingertips meet the counter first. The small Jin Ramen spicy packet stays sealed beyond them. "
        "Only the packet has terracotta red.",
        "- view through the pot handle opening\n"
        "- bent fingertips touch the counter before reaching the sealed packet behind them",
    ),
    "S087": (
        ["S003"],
        "Scene: look straight down at the quiet triangle of the water-filled pot, the woman's resting right hand "
        "and the small sealed Jin Ramen spicy packet. Let her hand lie easily open on the counter between the two, "
        "with the still surface visible. Only the packet has terracotta red.",
        "- direct overhead view\n"
        "- relaxed open right hand rests between still pot water and the sealed small packet",
    ),
    "S088": (
        ["S017"],
        "Scene: from low at the foot of the bed, look slightly up at the centre of the bare wall in the reference "
        "sleep suite. Glimpses of the quilted bed and desk frame the lower corners. Keep most of the wall plain and "
        "leave mid-frame clear where the next shot will place a clock. No one is present.",
        "- low view from the bed foot\n"
        "- bare wall and clear centre with no clock\n"
        "- small glimpses of the bed and desk below",
    ),
    "S089": (
        ["S001", "S088"],
        "Scene: a broad, nearly front-facing view of the quiet kitchen from across the room. The counter and "
        "wall fill the view under the small warm light. At the upper right, hang one numeral-free wall "
        "clock reading eleven, its diameter about one-eighth of the full frame height. Keep the kitchen as the "
        "main subject. No people or packet.",
        "- broad view of the kitchen with the counter and wall\n"
        "- numeral-free clock at upper right reading eleven\n"
        "- the wall clock is small, roughly one-eighth of the frame height",
    ),
    "S091": (
        ["S003"],
        "Scene: look steeply down beside the upper shelf across the woman's shoulder. Her hand rests on the worktop "
        "in front of the creased Jin Ramen spicy packet; the pot handle can graze the lower edge while the packet "
        "and hand stay higher. Only the packet has terracotta red.",
        "- steep view beside the shelf\n"
        "- woman at the counter with one resting hand and a creased packet ahead\n"
        "- pot handle at the lower edge",
    ),
    "S092": (
        ["S003"],
        "Scene: a close worktop-height view toward the front of the small Jin Ramen spicy packet with the woman's "
        "fingertips resting easily alongside it. Frame both just above the subtitle area, with broad dark wall "
        "above for the eventual question. Only the packet is terracotta red.",
        "- close worktop-level view of the packet and relaxed fingertips side by side\n"
        "- open dark wall above for an overlay",
    ),
    # 작은 관찰
    "S093": (
        ["S001", "S089"],
        "Scene: a low oblique upward view from in front of the sink. The shelf's side enters diagonally on the "
        "left. High at right the unnumbered clock reads eleven, with a sliver of cabinet light touching its hands. "
        "Leave dark space around the hands for a slight change in light.",
        "- low diagonal view from the sink\n"
        "- shelf edge at left\n"
        "- clock at eleven high right, its hands softly lit",
    ),
    "S094": (
        ["S042"],
        "Scene: a far wide view across the dining room at the empty table and chair. The ceiling light falls on the "
        "bare tabletop and the chair casts a long soft shadow onto the floor. Leave the foreground floor open.",
        "- far wide view of one empty chair at the bare table under ceiling light\n"
        "- long shadow on the open floor",
    ),
    "S095": (
        ["S042"],
        "Scene: directly overhead above the empty oval patch of light next to the dinner table. Let the chair legs "
        "enter only at its perimeter, together with the thin shadow cast along the wall. The centre of the patch "
        "stays quiet.",
        "- direct overhead view of an empty oval pool of light\n"
        "- only chair legs and the wall shadow at its perimeter",
    ),
    # 마무리 인사
    "S096": (
        ["S001", "S005"],
        "Scene: a quiet high diagonal view from the corner opposite the sink, framing the filled pot and the small "
        "Jin Ramen spicy packet beside it against the wall clock above at eleven. The worktop light catches one "
        "corner of the packet in terracotta red. Leave the water surface visible. The kitchen is empty.",
        "- high diagonal still life of filled pot, smaller packet and clock at eleven\n"
        "- only one packet corner catches terracotta-red light\n"
        "- no people",
    ),
    "S097": (
        ["S001"],
        "Scene: look through a narrow doorway gap from the dark hall. A distant pot handle and one small terracotta "
        "Jin Ramen spicy packet corner catch the last bit of kitchen light beyond the partly occluded worktop. "
        "Leave the long door-frame shadow free to move over the foreground floor. No people.",
        "- narrow view from the hall through a doorway gap\n"
        "- distant pot handle and tiny packet corner\n"
        "- long door-frame shadow in the foreground",
    ),
}


def path(name, suffix=".png"):
    return os.path.join(OUT, f"{name}{suffix}")


def verdict(name):
    result = path(name, ".check.txt")
    if os.path.exists(result):
        with open(result, encoding="utf-8") as source:
            for line in source:
                if line.startswith("VERDICT:"):
                    outcome = line.split(":", 1)[1].strip()
                    if outcome in {"PASS", "FAIL"}:
                        return outcome
    return ""


def instructions(name):
    lead, scene, brief = SHOTS[name]
    comp = INFO[name]["comp"]
    frame = FRAME[comp]
    refs = [path(ref) for ref in lead]
    descriptions = [f"the preceding shot {ref} (keep the relevant details)" for ref in lead]
    if lead and name in KITCHEN_SHOTS and lead[0] in KITCHEN_SHOTS:
        descriptions[0] = "the same kitchen (keep its layout and props)"
    if lead and name in LAB_SHOTS and lead[0] == "S017":
        descriptions[0] = "the same sleep laboratory suite (keep the layout and furnishings)"
        if name in LAB_VOLUNTEER_SHOTS:
            descriptions[0] = "the same sleep laboratory suite and anonymous volunteer (keep both consistent)"
    if lead and lead[0] == "S062":
        descriptions[0] = "the same kitchen counter and Korean pear (keep the props consistent)"
    if name in DINNER_SHOTS and lead and lead[0] == "S042":
        descriptions[0] = "the revised dinner in S042 (match its table, ceramic vessels and dish placement)"
        if name == "S011":
            descriptions[0] = "the revised dinner in S042 (match only the food, vessels and place-setting layout)"
    if name in BAG_SHOTS:
        descriptions = [f"the bag and lunchbox in {ref} (match their proportions and construction only)" for ref in lead]
        if name == "S053":
            descriptions[0] = "S051 (match the substantial scale of the bag relative to the woman and desk)"
    if name in DINNER_SHOTS or name in BAG_SHOTS:
        versions = (2,) if name == "S058" else (3, 2, 1)
        backups = (path(f"{name}_v{version}") for version in versions)
        old = next((backup for backup in backups if os.path.isfile(backup)), None)
        if old:
            refs.insert(0, old)
            subject = "meal" if name in DINNER_SHOTS else "bag and lunchbox"
            descriptions.insert(0, f"the original {name} (keep camera, pose and lighting, replace its {subject})")
    if name in CHAR_SHOTS:
        refs.append(CHARACTER_SHEET)
        descriptions.append("the character sheet of the recurring woman")
    if name in RAMEN_SHOTS:
        refs.append(RAMEN_REF)
        descriptions.append("a photo of the Jin Ramen spicy packet")

    prompt_parts = []
    if descriptions:
        numbered = "; ".join(f"{index}) {description}" for index, description in enumerate(descriptions, 1))
        prompt_parts.append(f"Reference images: {numbered}.")
    prompt_parts.append(STYLE_NIGHT)
    if name in DAY_SHOTS:
        prompt_parts.append(DAYLIGHT)
    prompt_parts.extend((FRAME_FULL if comp == "화면 가득" else FRAME_OBJ, scene))
    brief += CHECK_COMMON
    if name in DINNER_SHOTS:
        prompt_parts.extend((DINNER, DINNER_LAYOUT))
        if name == "S057":
            prompt_parts.append(
                "Dinner is over: leave just the single rice grain on its rim, a trace of soup with a tiny tofu piece, "
                "one folded strip of kimchi, one partly eaten slice of rolled omelet, and a few spinach stems on "
                "their three round plates. Keep the same rectangular plate, with the mackerel half-eaten: its frame "
                "of pale spine and fine rib bones is visible where the flesh was picked away, and a little browned "
                "striped skin and flesh remain at the narrow tail end. Keep the rice rim as the focus, with soft but "
                "recognizable leftovers around it."
            )
            brief += (
                "\n- nearly empty rice and soup bowls, three round plates with small recognizable kimchi, omelet and "
                "spinach remnants, and a long rectangular plate with half-eaten grilled mackerel, an exposed spine "
                "and rib bones, and some striped skin at the tapered tail end"
            )
        else:
            brief += f"\n- {DINNER_CHECK}"
    if name in BAG_SHOTS:
        prompt_parts.append(BAG)
        brief += f"\n- {BAG_CHECK}"
    if name in CHAR_SHOTS:
        prompt_parts.append(PERSON)
        brief += (
            "\n- the visible details of the woman match the character sheet: shoulder-length black hair, oatmeal-beige "
            "long sleeves, dark blue-grey trousers; accept any of these details outside the specified framing"
        )
    if name in LAB_SHOTS:
        prompt_parts.append(LAB)
        brief += "\n- no window, clock, wall decorations or signs in the laboratory suite"
        if name in LAB_VOLUNTEER_SHOTS:
            prompt_parts.append(LAB_VOLUNTEER)
    if name in KITCHEN_SHOTS:
        prompt_parts.append(KITCHEN)
        brief += "\n- any visible clock face is numeral-free and reads eleven o'clock"
    if name in RAMEN_SHOTS:
        if name not in RAMEN_POT_SCALE_SHOTS:
            prompt_parts.append(RAMEN_DEFAULT_SCALE)
        prompt_parts.append(RAMEN)
        brief += "\n- any Jin Ramen packet is red and yellow, and its logo, where legible, reads exactly '진라면'"
    if INFO[name]["accent"] == "—":
        prompt_parts.append(NO_ACCENT)
        brief += "\n- no vermilion or other accent color"
    prompt_parts.extend((SUB_FULL if frame == FULL else SUB[OBJ], NOTEXT))
    brief += SUB_BRIEF_FULL if frame == FULL else SUB_BRIEF[OBJ]
    return refs, " ".join(prompt_parts), brief


def draw(name):
    refs, prompt, brief = instructions(name)
    with open(path(name, ".prompt.txt"), "w", encoding="utf-8") as output:
        output.write(prompt + "\n")
    result = subprocess.run([GEN, ",".join(refs), prompt, path(name)],
                            capture_output=True, text=True, env=ENV)
    with open(path(name, ".log"), "w", encoding="utf-8") as output:
        output.write(result.stdout + result.stderr)
    if result.returncode or not os.path.exists(path(name)):
        return False

    check(name, brief)
    return True


def check(name, brief):
    for _ in range(2):  # 검수가 판정을 못 내면 한 번 더
        result = subprocess.run([CHECK, path(name), brief], capture_output=True, text=True, env=ENV)
        with open(path(name, ".check.txt"), "w", encoding="utf-8") as output:
            output.write(result.stdout + result.stderr)
        outcome = verdict(name)
        if outcome:
            return outcome
    return ""


def job(name):
    started = monotonic()
    retries = 0
    needs_draw = not os.path.exists(path(name))
    while True:
        if needs_draw and not draw(name):
            result = "FAIL to draw (see .log)"
            break
        result = verdict(name) or "NO VERDICT"
        if result != "FAIL" or retries == RETRIES:
            break
        retries += 1
        for suffix in (".png", "_paper.png", ".check.txt", ".log"):
            if os.path.exists(path(name, suffix)):
                shutil.move(path(name, suffix), path(name, f"_try{retries}{suffix}"))
        needs_draw = True
    return f"{name}: {result} (다시 그림 {retries}번, {monotonic() - started:.1f}초)"


def compare():
    font = ImageFont.truetype("/System/Library/Fonts/AppleSDGothicNeo.ttc", 22, index=6)
    tw, th, band, gap, cols = 480, 270, 34, 14, 4
    for number, (_, first, last) in enumerate(PARTS, 1):
        shots = [shot for sec in DATA["sections"][first:last] for scene in sec["scenes"] for shot in scene["shots"]]
        rows = (len(shots) + cols - 1) // cols
        sheet = Image.new("RGB", (gap + cols * (tw + gap), gap + rows * (band + th + gap)), "white")
        drawing = ImageDraw.Draw(sheet)
        for i, shot in enumerate(shots):
            x, y = gap + (i % cols) * (tw + gap), gap + (i // cols) * (band + th + gap)
            drawing.text((x, y + 6), f"{shot['id']} · {shot['scene']}", fill="black", font=font)
            src = path(shot["id"])
            if os.path.exists(src):
                with Image.open(src) as image:
                    sheet.paste(image.convert("RGB").resize((tw, th), Image.Resampling.LANCZOS), (x, y + band))
            else:
                drawing.rectangle((x, y + band, x + tw, y + band + th), outline="gray")
        sheet.save(os.path.join(HERE, f"compare_{number}.jpg"), quality=72, optimize=True)


if __name__ == "__main__":
    pictured = {shot["id"] for shot in ALL if shot["src"] in {"new", "drawn"}}
    if set(SHOTS) != pictured:
        sys.exit(f"샷 목록 불일치: {', '.join(sorted(set(SHOTS) ^ pictured))}")
    requested = list(dict.fromkeys(sys.argv[1:]))
    if requested:
        todo = requested
    else:
        todo = [shot["id"] for shot in ALL if shot["id"] in pictured and not os.path.isfile(path(shot["id"]))]
        print(f"기존 그림 {len(pictured) - len(todo)}장 건너뜀 · 새 그림 {len(todo)}장", flush=True)
    if set(todo) - SHOTS.keys():
        sys.exit(f"그림 대상이 아닌 샷: {', '.join(sorted(set(todo) - SHOTS.keys()))}")

    os.makedirs(OUT, exist_ok=True)
    done = set()
    while len(done) < len(todo):  # 함께 그리는 참조 샷이 끝나야 다음 샷을 그린다.
        wave = [name for name in todo if name not in done
                and not any(ref in todo and ref not in done for ref in SHOTS[name][0])]
        if not wave:
            sys.exit("샷 참조가 서로 순환합니다.")
        with ThreadPoolExecutor(3) as executor:
            for line in executor.map(job, wave):
                print(line, flush=True)
        done.update(wave)
    compare()
    print("비교 화면:", ", ".join(f"compare_{k}.jpg" for k in range(1, len(PARTS) + 1)))
