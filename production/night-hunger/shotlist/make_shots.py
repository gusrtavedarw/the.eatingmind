"""콘티를 4초 기준으로 나눈 샷 리스트와 검토 데이터를 만든다."""

import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "storyboard"))
from make_conti import (
    F, O, G, I, TIME_LABELS, COMPARISON_LABELS, MORNING_LABELS,
    REVIEW, SCRIPT, SHOT_MAX_SECONDS, TIMING, mmss, norm, write_json,
)


def view(pic, accent=None, *, comp=None, motion=None, sound=None, screen=None):
    return {key: value for key, value in {
        "pic": pic, "accent": accent, "comp": comp, "motion": motion, "sound": sound, "screen": screen,
    }.items() if value is not None}


# 콘티의 문장 조각 순서와 같은 순서로 샷마다 새 화면을 정한다.
# 한 샷인 장면은 콘티 화면을 쓴다. 화면 글자는 편집 단계에서 얹는다.
SPLITS = {
    "C01": [
        view("부엌 문간에서 선반과 싱크대를 비스듬히 본다. 숫자 없는 벽시계는 열한 시를 가리키고, 싱크대 끝 컵에는 물기 어린 칫솔이 꽂혀 있다. 선반 위에는 무지 라면 봉지가 놓여 있다."),
        view("선반 맞은편에서 상판 위쪽을 본다. 접힌 라면 봉지의 윗모서리 뒤로 타일 줄눈이 비스듬히 지나고, 아직 손은 화면에 들어오지 않는다.", "선반 위 라면 봉지"),
    ],
    "C03": [
        view("조리대 모서리 높이에서 본다. 내려놓은 봉지 한쪽은 상판에 닿아 있고, 얇은 긴소매 아래의 오른손은 봉지 끝에서 막 떨어져 멈췄다.", "라면 봉지",
             motion="조리대로 바로 컷, 손이 멈춘 채 머묾", sound="냉장고의 낮은 울림"),
        view("수도꼭지 옆 위에서 냄비 속을 내려다본다. 물줄기가 바닥으로 떨어져 수면이 넓어진다. 조리대 모서리에 봉지 끝이 보인다.", "봉지 끝",
             motion="수도꼭지 아래로 바로 컷", sound="냄비에 물이 차는 소리"),
    ],
    "C05": [
        view("싱크대 반대쪽 어깨 높이에서 밤 조리대를 본다. 물줄기가 멎은 냄비에 작은 물결이 남고, 옆에 놓인 봉지 가장자리로 손이 다가온다.", "냄비 옆 라면 봉지",
             motion="밤 부엌으로 바로 컷", sound="냉장고의 낮은 울림"),
        view("조리대 끝을 따라 낮게 본다. 냄비 손잡이 너머로 봉지의 주름이 보이고, 오른손은 봉지 앞 상판에 닿은 채 멈춰 있다.", "봉지의 주름",
             motion="질문 뒤 짧게 머문 뒤 인사로 컷", sound="질문 뒤 짧은 쉼"),
    ],
    "C06": [
        view("공용 8초 키네틱 인사의 전반부. 슬로건과 2편 오브제의 전환을 인사 데이터에서 정한다.", "인사에서 정함", motion="공용 인사 전반 · 자막 끔", screen="공용 슬로건"),
        view("공용 8초 키네틱 인사의 후반부. 채널과 화자 인사 뒤 본편으로 자른다.", "인사에서 정함", motion="공용 인사 후반 · 자막 끔", screen="채널·화자 인사"),
    ],
    "C07": [
        view("종이 위 같은 밥그릇과 반찬 접시 두 벌을 위에서 나란히 본다. 담긴 양도 같다. 왼쪽에 아침 창틀의 가는 그림자, 오른쪽에 저녁 등이 만든 둥근 그늘을 그린다. 위쪽은 연도 글자 자리로 비운다.", "—",
             motion="인사에서 바로 컷", screen="2013"),
        view("아침과 저녁의 상을 탁자 높이에서 마주 본다. 왼쪽에는 창틀의 빛이, 오른쪽에는 등 아래에서 식기에 손을 대는 가는 소매가 보인다.", "—"),
        view("두 상차림을 낮은 사선으로 본 짝 도판. 왼쪽에는 밝은 창빛이 상판을 가르고 오른쪽에서는 저녁 등빛이 밥그릇에 닿는다. 두 쪽의 밥그릇 높이와 반찬 양을 맞춘다.", "저녁 쪽 그릇 테두리"),
        view("밤 부엌의 가스레인지 위에서 수직으로 내려다본다. 불 꺼진 화구 위 냄비와 옆 조리대의 라면 봉지가 나란히 보인다. 소매 끝으로 드러난 손은 손가락을 가볍게 편 채 조리대 가장자리에 놓여 있다.", "라면 봉지",
             comp=F, motion="밤 부엌으로 짧게 돌아옴", sound="냉장고의 낮은 울림"),
    ],
    "C09": [
        view("어두운 실험실을 출입구 위쪽 모서리에서 비스듬히 내려다본다. 좁은 침대 옆 작은 책상에는 갓을 씌운 낮은 등 하나가 켜져 있다. 갓 밑 책상 한 귀퉁이에만 빛이 닿고 방의 나머지는 그늘에 잠겨 있다."),
        view("침대 발치 높이에서 실험실의 민벽을 정면으로 본다. 아래 귀퉁이에 침대 발치와 책상 옆면이 들어오고, 벽 위쪽에는 시계가 걸릴 법한 빈 면이 넓게 남는다."),
        view("책상 옆을 상판 높이에서 본다. 한쪽 끝에 종이 응답지와 그 앞에 가만히 놓인 참가자의 손이 낮게 들어온다. 반대편에는 크림색 여백을 넓게 남긴다."),
    ],
    "C10": [
        view("크림색 바탕에 실험실 하루의 길이를 나타낼 자리를 비운다. 처음에는 하루를 뜻하는 글자 하나만 띄운다.",
             screen="24시간"),
        view("같은 글자 옆에 화살표와 줄어든 하루 길이를 놓는다. 다음에 기상·식사·수면 표식이 들어갈 아래쪽 여백을 남긴다.",
             motion="같은 자리에서 줄인 하루 길이 표시", screen="24시간 → 20시간"),
    ],
    "C11": [
        view("하루 길이 글자 아래에 기상·끼니·수면 표식을 같은 높이로 놓는다. 기상부터 잠자리까지의 간격이 보이게 한다.",
             motion="기상에서 끼니와 수면까지 차례로 표시", screen="24시간 → 20시간"),
        view("다음 날에도 같은 간격으로 표식을 놓는다. 같은 순서의 끼니 하나만 주홍으로 짚고 나머지는 먹선으로 둔다.",
             motion="다음 날 표식을 같은 간격으로 놓음", screen="24시간 → 20시간"),
    ],
    "C12": [
        view("끼니 표식은 위에 둔 채 위아래 두 줄에 눈금을 놓는다. 첫날의 일정과 몸의 시간이 맞아 있는 자리에서 시작한다.",
             motion="앞 화면에서 두 줄 등장", screen="24시간 → 20시간"),
        view("날을 반복할수록 위 줄 일정 눈금이 아래 줄 눈금보다 4시간씩 앞쪽에 놓인다. 같은 끼니 표식 하나만 위 눈금을 따라 움직인다.",
             motion="위 줄 눈금과 끼니 표시가 앞서 감", screen="24시간 → 20시간"),
    ],
    "C13": [
        view("같은 길이의 공복 막대 두 개를 위아래로 나란히 놓는다. 위 막대 끝은 아침 해, 아래 막대 끝은 저녁 등에 닿는다. 막대의 시작점과 끝점은 가로 위치를 맞춘다.", "저녁 등",
             motion="같은 길이의 막대와 두 끝점을 한눈에 보여 줌", screen=""),
        view("공복 막대가 있던 자리를 위아래 두 줄로 정리한다. 위 줄에 끼니 표식에서 이어지는 눈금을 놓고, 줄 왼쪽에 ‘밥 먹고 지난 시간’을 붙인다.", "위 줄의 끼니 표식",
             motion="두 줄 도식에서 위 줄 이름을 먼저 표시", screen="밥 먹고 지난 시간"),
        view("위 줄 아래에 하루를 나타내는 얇은 선을 놓고 왼쪽에 ‘몸의 시간’을 붙인다. 선에는 아침 해와 저녁 등만 작게 남긴다.", "위 줄의 끼니 표식",
             motion="아래 줄의 이름과 하루의 두 지점 표시", screen=TIME_LABELS),
    ],
    "C14": [
        view("위 줄에 끼니 뒤 같은 길이의 경과를 두 곳에 놓는다. 첫 번째 경과가 끝나는 지점에서 가는 선을 내리면 아래 줄의 몸의 아침에 닿는다.",
             motion="같은 경과를 표시하고 첫 연결선을 아침에 이음", screen=COMPARISON_LABELS),
        view("다른 날의 같은 끼니로 주홍 표식 하나를 옮긴다. 같은 길이의 경과 끝에서 내린 선은 아래 줄의 몸의 저녁에 닿는다. 앞 연결선은 먹선으로 남긴다.",
             motion="같은 끼니를 몸의 저녁에 연결", screen=COMPARISON_LABELS),
        view("위 줄의 같은 경과와 아래 줄의 몸의 아침·저녁을 좌우에 모두 둔다. 두 연결선은 먹선으로 두고 현재 읽는 끼니 하나에만 색을 남긴다.",
             motion="같은 경과와 두 연결선을 함께 멈춰 보여 줌", screen=COMPARISON_LABELS),
    ],
    "C15": [
        view("작은 실험 책상 아래만 종이 위에 그린다. 책상 앞으로 의자를 당기는 손과 의자 다리가 바닥에 닿은 자리가 낮게 보인다.", "—",
             sound="의자가 바닥을 스치는 소리", screen=""),
        view("종이 응답지의 눈금과 손가락을 위에서 가까이 본다. 한 손으로 종이 끝을 누르고 다른 손의 펜으로 눈금 위 한 곳을 표시한다.", "척도 위 응답점",
             sound="펜이 종이를 스치는 소리"),
        view("분석 책상 끝에 작은 계산기와 내려놓은 펜이 놓여 있다. 옆의 크림색 여백에 분석 인원을 띄운다.", "—",
             screen="11명 분석"),
    ],
    "C16": [
        view("실험실 책상 맞은편에서 낮은 시선으로 본다. 책상 모서리에 놓인 빈 컵 뒤로 고개를 돌린 참가자의 어깨 윤곽이 보인다.", "—",
             sound="낮은 실험실 방 소리"),
        view("시계가 보이지 않는 어두운 실험실 방을 참가자의 어깨 너머로 본다. 등불 끝에 종이 응답지를 들어 올린 두 손과 빈 벽이 보인다.", "—",
             motion="질문 뒤 짧게 머문 뒤 체온 흐름 도판으로 컷", sound="낮은 실험실 방 소리, 질문 뒤 짧은 쉼"),
    ],
    "C17": [
        view("심부 체온을 나타내는 완만한 선 한 줄이 종이 위로 이어진다. 선 아래에 글자 없는 작은 가로 눈금을 놓는다.", "체온 선 위에서 읽기 시작하는 한 점", screen="심부 체온"),
        view("체온 선과 그 아래 눈금의 한 자리를 짧은 세로선으로 연결하는 새 도판. 종이 아래쪽에 붙일 이름표 자리를 띄워 둔다.", "체온 선과 세로선이 만난 점", screen="심부 체온 · 생체 시각"),
    ],
    "C18": [
        view("체온 도판에서 두 비교가 이미 연결된 두 줄로 바로 돌아온다. 몸의 아침을 읽을 왼쪽에 가는 먹선 표시를 둔다.",
             motion="완성된 두 줄로 컷", screen=COMPARISON_LABELS),
        view("아래 줄 왼쪽의 몸의 아침에 참가자 평균 최저 표지를 붙인다. 오른쪽의 저녁 자리도 동시에 보인다.",
             motion="아래 줄에 최저 표지 등장", screen=MORNING_LABELS),
    ],
    "C21": [
        view("집의 저녁 식탁을 대각선으로 내려다본다. 작은 반찬 접시와 비스듬히 놓인 젓가락 옆에 펼친 손바닥이 느슨하게 얹혀 있다.", "—",
             screen="섭취 열량"),
        view("밥상 맞은편에서 낮게 본다. 상판 위 수저와 그릇 뒤로, 한 사람이 식탁 끝에 팔을 편히 기대고 있다. 얼굴은 화면 바깥이다.", "—",
             screen="섭취 열량 · 뚜렷한 시간대별 변화 없음"),
        view("저녁 실내등 아래, 식탁 끝에 얹힌 손등과 소매를 창가 쪽에서 옆으로 본다. 방 안의 빛과 어두운 창이 서로 마주한다.", "—"),
        view("식탁에서 살짝 물러난 의자를 사선으로 본다. 팔을 아래로 내린 손가락이 무릎 위에 편하게 놓이고, 상판 끝에는 접은 천 한 장이 보인다.", "—"),
    ],
    "C24": [
        view("부엌 문턱에서 보는 저녁 식탁. 남은 빈 그릇 한 개와 뒤로 물러난 의자가 실내등 아래 놓여 있다.", "그릇의 얇은 테두리"),
        view("식탁에 두 팔을 두지 않은 빈자리 시점. 그릇 옆에 내려놓은 숟가락과 옅은 원형 자국을 본다.", "그릇의 얇은 테두리"),
        view("창가 쪽에서 방 안을 내려다본다. 창 밖이 어두워졌고 그릇 하나는 식탁의 빛이 닿는 자리에 들어 있다.", "그릇의 얇은 테두리"),
    ],
    "C25": [
        view("사무실 책상 아래를 무릎 높이에서 본다. 가방 지퍼가 벌어지고 손이 도시락 뚜껑 끝에 닿는다.", "닫힌 도시락 뚜껑", sound="점심 무렵 사무실 소리"),
        view("책상 위에 글자 없는 전화가 진동한다. 도시락으로 가던 손이 책상 모서리 위로 방향을 바꾼다. 열린 가방 안에 뚜껑이 보인다.", "도시락 뚜껑 모서리", sound="전화 진동 한 번"),
    ],
    "C28": [
        view("현관 문턱의 안쪽에서 내려다본 가방. 어깨에서 내려온 가방 한쪽이 바닥에 먼저 닿고 벌어진 틈으로 도시락이 보인다.", "가방 속 뚜껑", sound="가방이 내려앉는 소리"),
        view("식탁 모서리에서 본 손. 밥과 반찬이 담긴 식기가 아직 가지런하지 않고, 손이 그릇을 서둘러 당긴다.", "밥그릇 가장자리", sound="그릇이 상판에 스치는 소리"),
        view("식사 뒤 흐트러진 식기 사이, 밥그릇 가장자리에 붙은 밥알 하나를 본다. 손은 식탁 가장자리에 느슨하게 닿아 있다.", "밥그릇 가장자리"),
    ],
    "C29": [
        view("오후 사무실 창 쪽에서 책상 아래를 내려다본다. 가방 손잡이 그림자 사이로 한 번도 열린 적 없는 도시락 뚜껑이 떠오른다.", "닫힌 도시락 뚜껑", motion="낮의 사무실로 바로 컷"),
        view("위에서 본 타원형 도시락 뚜껑. 화면 오른쪽에서 들어온 손이 세 시 방향 테두리에 걸린다. 손목과 뚜껑 위쪽 모서리의 자리를 다음 접시 샷에 맞춘다.", "닫힌 도시락 뚜껑",
             motion="다음 접시의 손·테두리 위치에 맞춰 컷", sound="사무실 소리 잦아듦"),
    ],
    "C30": [
        view("위에서 본 씻은 빈 타원형 접시. 앞 샷과 같은 화면 오른쪽에서 손이 들어와 세 시 방향 테두리를 쥔다. 접시 아래에는 싱크대의 물기가 남고, 바로 옆으로 방금 치운 식탁의 빈 상판과 접시가 놓였던 옅은 둥근 자국이 보인다.", "—",
             motion="앞 도시락 뚜껑의 손 위치와 맞춰 바로 컷", sound="물기 묻은 접시를 쥐는 소리"),
        view("건조대 옆 낮은 시점. 젖은 접시가 다른 접시 사이에 비스듬히 들어가고 손끝이 테두리를 놓는다.", "—", sound="접시와 건조대가 닿는 소리"),
    ],
    "C32": [
        view("조리대 위 낮은 시점에서 도마를 본다. 한 손으로 배를 짚고 다른 손으로 칼을 내려 한 조각을 가른다.", "칼끝 옆 배 단면"),
        view("도마 옆면 높이의 새 그림. 분리된 배 조각의 단면에 과즙 방울이 맺히고 그 뒤에 칼이 눕는다.", "배 단면의 과즙", sound="도마 소리가 잦아듦"),
    ],
    "C33": [
        view("설거지를 마친 두 손 중 한 손이 마른 행주 위에 잠시 놓인다. 조리대 끝 배 단면은 작게 한 귀퉁이만 보인다.", "조리대 끝 배 단면"),
        view("잘린 배 쪽에서 마주 본 손. 손끝이 배 조각에 닿기 직전이며 뒤로 물기 남은 싱크대가 희미하게 이어진다.", "배 단면"),
    ],
    "C34": [
        view("물기를 닦은 조리대와 열린 주방 문을 옆에서 본다. 문 너머에는 식탁 의자의 등받이가 걸리고, 조리대 끝에 배 조각이 조용히 놓인다.", "배 단면"),
        view("화면을 둘로 나누어, 왼쪽의 닫힌 도시락 뚜껑과 오른쪽의 씻은 접시를 같은 높이와 시점으로 나란히 본다. 잠금턱과 물기가 각각 드러난다.", "닫힌 도시락 뚜껑"),
        view("식탁 모서리에 두 손이 천을 접어 내려놓는다. 상판에 남은 흐린 물자국 한 줄이 반대편 의자 쪽을 향한다.", "—"),
        view("저녁 식탁 맞은편 벽에서 방 안을 본다. 닦은 상판과 조리대 사이에 작은 빈자리 하나가 남고 그 끝에 엷은 실내등 빛이 닿는다.", "—",
             sound="두 공간의 잔향이 차례로 잦아듦"),
    ],
    "C35": [
        view("부엌 옆벽에 가까이 서서 올려다본 벽시계. 숫자 없는 시곗바늘이 열한 시를 가리키고, 아래쪽 선반에 봉지가 놓였던 빈자리가 보인다.", "—"),
        view("수도꼭지 쪽 어깨 높이에서 조리대를 사선으로 본다. 잠긴 수도꼭지 아래 냄비 수면은 고요하고, 옆에 내려놓은 봉지에는 손끝이 만든 구김이 남아 있다.", "라면 봉지"),
    ],
    "C36": [
        view("조리대 위에서 거의 수직으로 내려다본다. 얇은 긴소매의 오른손 검지가 봉지 가장자리를 누르며 선반에서 꺼낼 때 구겨졌던 자리에 주름이 모인다.", "봉지에 생긴 주름", sound="바스락 한 번, 뒤에 한 박자 쉼"),
        view("싱크대 쪽에서 조리대에 비치는 봉지와 오른손의 맺힌 그림자를 본다. 바스락 소리가 잦아든 뒤 손끝이 제자리에 멈춰 있다.", "—"),
        view("조리대 끝 낮은 옆자리에서 봉지를 본다. 들린 봉지 귀퉁이에 손끝 그림자가 떨어지고 그 뒤에 물 받은 냄비의 둥근 몸통이 가려진 채 보인다.", "봉지 귀퉁이", motion="속말을 들려주며 잠시 머묾"),
    ],
    "C38": [
        view("부엌 문간 쪽의 넓은 그림. 같은 얇은 긴소매의 어른이 조리대 앞에 뒷모습으로 서 있다. 그늘에 든 얼굴 너머로 벽시계와 칫솔이 꽂힌 컵, 물 받은 냄비와 봉지가 한눈에 들어온다.", "조리대 위 라면 봉지"),
        view("조리대 맞은편의 낮은 사선 구도. 옆으로 돌린 얼굴은 그림자에 숨고, 오른손이 상판 모서리에 놓인다. 칫솔 컵 뒤로 봉지 한 귀퉁이가 보인다.", "봉지 한 귀퉁이"),
        view("열린 현관에서 밤 부엌을 깊게 본다. 현관의 회색 운동화가 가깝고, 멀리 조리대 앞에 선 사람의 등 옆으로 냄비와 봉지가 작게 보인다.", "멀리 보이는 라면 봉지"),
    ],
    "C39": [
        view("조리대에 선 사람의 눈높이에서 숫자 없는 벽시계를 정면으로 본다. 화면 아래에 물 받은 냄비의 손잡이와 봉지 귀퉁이가 걸린다.", "봉지 귀퉁이",
             motion="벽시계로 바로 컷", sound="낮은 부엌 방 소리"),
        view("해가 조금 남은 저녁의 식탁. 옆에서 낮게 비치는 빛에 밥그릇과 젓가락, 밥그릇 쪽으로 들어오는 소매 끝이 보인다.", "—"),
    ],
    "C43": [
        view("부엌 쪽 식탁 모서리에서 조리대를 낮게 바라본다. 잠긴 수도꼭지와 냄비가 나란히 걸리고, 봉지에 닿기 전의 손이 상판 쪽으로 천천히 내려온다."),
        view("냄비 손잡이 옆에서 상판을 가로질러 본다. 닫힌 봉지가 손 너머에 있고 가볍게 굽은 손가락이 조리대에 먼저 닿는다."),
        view("조리대를 위에서 비스듬히 본다. 물 받은 냄비와 닫힌 봉지 사이에 오른손을 편하게 놓는다. 냄비의 물 표면과 손, 봉지 모두 잠잠하다.",
             motion="편하게 놓인 손 위에 잠시 머묾"),
    ],
    "C44": [
        view("침대 발치에서 실험실 민벽을 정면으로 보는 새 구도. 아래 모서리에 침대와 책상이 조금 걸린다. 다음 샷에서 벽시계가 놓일 화면 가운데는 비어 있다.",
             motion="시계 없이 빈 벽 가운데에 머묾", sound="낮은 실험실 방 소리"),
        view("같은 높이의 정면 구도로 부엌 벽을 본다. 실험실 벽에서 비워 둔 위치에 열한 시를 가리키는 숫자 없는 벽시계가 들어온다. 화면 아래로 타일 윗선이 가로로 지난다.",
             motion="빈 벽 가운데에 벽시계 위치를 맞춰 바로 컷", sound="냉장고의 낮은 울림"),
    ],
    "C46": [
        view("부엌 선반 옆 높은 자리에서 조리대를 비스듬히 내려다본다. 손을 얹은 사람 앞에 구겨진 라면 봉지가 놓였고, 냄비 손잡이는 화면 아래로 비껴난다.",
             motion="봉지 앞 장면으로 바로 컷", sound="낮은 부엌 방 소리", screen=""),
        view("조리대 모서리 높이에서 봉지 정면을 마주 본다. 손끝은 봉지 옆에 편하게 놓이고, 봉지 위의 어두운 벽에 글자를 띄울 여백이 있다.",
             motion="페이퍼로지로 질문을 띄운 뒤 한 박자 머묾", sound="‘지금 몇 시일까?’ 뒤 한 박자 쉼", screen="지금 몇 시일까?"),
    ],
    "C48": [
        view("식탁과 빈 의자를 멀찍이 본다. 천장 조명 아래 상판과 바닥의 해칭이 길게 이어지며 자막 자리를 남긴다.", "—", motion="바로 컷, 정지에 가까움", sound="방 소리만 남김"),
        view("식탁 옆의 비어 있는 타원형 빛을 낮은 사선에서 본다. 의자 다리와 벽의 얇은 그림자만 둘레에 남아 있다.", "—",
             motion="마지막 질문 뒤 한 박자 고정, 마무리 인사로 컷", sound="마지막 질문 뒤 한 박자 쉼"),
    ],
    "C49": [
        view("싱크대 맞은편에서 본 밤 정물. 조리대 위 냄비 옆 라면 봉지와 그 위쪽에 걸린 열한 시 벽시계가 사선으로 들어온다. 사람 없이 조용한 빛을 둔다.",
             motion="질문 뒤 한 박자를 받은 컷"),
        view("부엌 바깥 복도에서 문 너머를 본다. 조리대 위 냄비 손잡이와 봉지 한 귀퉁이가 어둠 속에 걸리고, 더 가까이에는 문틀 그림자가 길게 남는다.", "봉지 한 귀퉁이",
             motion="짧게 어두워짐"),
    ],
}

# 앞 화면을 참고해 구도나 상태를 잇는 샷. 번호는 장면 안에서 1부터 센다.
LINKS = {
    ("C01", 2): ("next", ("C01", 1)),
    ("C02", 1): ("next", ("C01", 1)),
    ("C03", 1): ("next", ("C02", 1)),
    ("C05", 1): ("next", ("C03", 2)),
    ("C10", 2): ("next", ("C10", 1)),
    ("C11", 1): ("next", ("C10", 2)),
    ("C11", 2): ("next", ("C11", 1)),
    ("C12", 1): ("next", ("C11", 2)),
    ("C12", 2): ("next", ("C12", 1)),
    ("C13", 1): ("ref", ("C12", 2)),
    ("C13", 2): ("next", ("C13", 1)),
    ("C13", 3): ("next", ("C13", 2)),
    ("C14", 1): ("next", ("C13", 3)),
    ("C14", 2): ("next", ("C14", 1)),
    ("C14", 3): ("next", ("C14", 2)),
    ("C18", 1): ("ref", ("C14", 3)),
    ("C18", 2): ("next", ("C18", 1)),
    ("C19", 1): ("next", ("C18", 2)),
    ("C20", 1): ("next", ("C19", 1)),
    ("C22", 1): ("ref", ("C20", 1)),
    ("C23", 1): ("next", ("C22", 1)),
    ("C30", 1): ("ref", ("C29", 2)),
    ("C30", 2): ("next", ("C30", 1)),
    ("C32", 2): ("next", ("C32", 1)),
    ("C35", 2): ("ref", ("C03", 2)),
    ("C36", 1): ("ref", ("C02", 1)),
    ("C37", 1): ("ref", ("C04", 1)),
    ("C38", 1): ("ref", ("C35", 2)),
    ("C40", 1): ("ref", ("C04", 1)),
    ("C41", 1): ("ref", ("C35", 2)),
    ("C42", 1): ("ref", ("C20", 1)),
    ("C43", 1): ("ref", ("C41", 1)),
    ("C43", 2): ("next", ("C43", 1)),
    ("C43", 3): ("next", ("C43", 2)),
    ("C44", 1): ("ref", ("C09", 2)),
    ("C44", 2): ("ref", ("C44", 1)),
    ("C45", 1): ("next", ("C44", 2)),
    ("C46", 1): ("ref", ("C36", 1)),
    ("C46", 2): ("next", ("C46", 1)),
    ("C47", 1): ("ref", ("C44", 2)),
    ("C49", 1): ("ref", ("C35", 2)),
}

NOTES = [
    ("기준 속도", TIMING),
    ("나누기", "5차 수정본을 4초에 1컷 내외로 나눴습니다. 본편 한 샷은 최대 6초입니다."),
    ("그림", "샷마다 새 그림을 그립니다. 구도나 상태를 이어 가는 샷은 표시된 앞 샷을 참고해 새로 그립니다."),
    ("첫 인사", "C06의 두 샷은 공용 8초 키네틱 인사의 전반과 후반을 표시합니다. 자막은 끕니다. 편별 오브제 9장은 5단계의 `intro.json`에서 배치합니다."),
    ("모션그래픽", "실험 일정과 결과를 두 줄 도식으로 설명합니다. 참가자 평균 최저 7:50·최고 19:50은 아래 줄에, 참가자 수와 호르몬 미측정은 도식 위에 표지로 붙입니다. 결말에서 배고픔과 섭취 열량을 비교하고, 부엌 벽시계 아래에 두 줄을 겹칩니다."),
    ("전환·소리", "C29의 도시락 뚜껑에서 C30의 씻은 접시로, C44의 실험실 빈 벽에서 부엌 벽시계로 이어 자릅니다. C05의 오프닝 질문과 C41의 ‘먹으라는 걸까요?’ 뒤 짧게 쉽니다. C36의 바스락, C46의 ‘지금 몇 시일까?’, C48의 마지막 질문 뒤 각각 한 박자 둡니다."),
    ("화면 글자", "요점은 편집 단계에서 페이퍼로지로 얹습니다. 도식의 위 줄은 ‘밥 먹고 지난 시간’, 아래 줄은 ‘몸의 시간’입니다. C15에 ‘11명 분석’, C46에 ‘지금 몇 시일까?’를 띄웁니다. 냄비에 물을 받기 전의 속말과 ‘저녁이니까 배고플 때가 됐네’는 자막으로만 보입니다."),
]


def review_image(sid):
    png = HERE / "gen" / f"{sid}_paper.png"
    jpg = REVIEW / "img" / f"{sid}.jpg"
    if png.is_file() and (not jpg.is_file() or jpg.stat().st_mtime < png.stat().st_mtime):
        from PIL import Image

        jpg.parent.mkdir(exist_ok=True)
        with Image.open(png) as image:
            image.convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS).save(jpg, quality=84)
    return f"img/{jpg.name}" if jpg.is_file() else None


def build_shots(conti):
    scenes = {c["id"]: c for sec in conti["sections"] for c in sec["cuts"]}
    split_counts = {cid: len(c["parts"]) for cid, c in scenes.items() if len(c["parts"]) > 1}
    if split_counts != {cid: len(parts) for cid, parts in SPLITS.items()}:
        raise ValueError("콘티 문장 조각과 샷 화면의 수가 다릅니다.")

    shots, sections, shot_ids = [], [], {}
    for sec in conti["sections"]:
        sec_scenes = []
        for c in sec["cuts"]:
            parts = c["parts"]
            elapsed = c["t0"]
            mine = []
            for number, (phrase, d, variation) in enumerate(zip(parts, c["part_durations"], SPLITS.get(c["id"], [{}])), 1):
                sid = f"S{len(shots) + 1:03d}"
                details = {key: c[key] for key in ("pic", "comp", "accent", "motion", "sound", "screen")}
                if number > 1:
                    details.update(motion="바로 컷", sound="", screen="")
                details.update(variation)
                details["sound"] = details["sound"] or "앞 샷에서 이어짐"

                mg, intro = details["comp"] == G, details["comp"] == I
                if not intro and d > SHOT_MAX_SECONDS:
                    raise ValueError(f"{sid} ({c['id']}) 길이가 6초를 넘습니다. {d:.2f}초")
                img = review_image(sid) if not (mg or intro) else None
                src, label = ("drawn", "그림 있음") if img else ("new", "그림 3단계 예정")
                if mg:
                    src, label = "mg", "모션그래픽(5단계)"
                elif intro:
                    src, label = "intro", "인사"

                ref, ref_type = "", ""
                key = (c["id"], number)
                if key in LINKS:
                    ref_type, reference = LINKS[key]
                    ref = shot_ids[reference]
                    label += f" · {ref}" + (" 다음 상태" if ref_type == "next" else " 구도 참고")
                shot_ids[key] = sid
                # 0.1초 경계를 반올림한 뒤 샷 길이를 구해 화면 표기와 시간 막대를 맞춘다.
                shot = dict(id=sid, scene=c["id"], part=f"{number}/{len(parts)}", t0=round(elapsed, 1),
                            dur=round(round(elapsed + d, 1) - round(elapsed, 1), 1),
                            start=mmss(elapsed), end=mmss(elapsed + d), text=phrase, src=src, src_label=label,
                            old="", mg=mg, intro=intro, ref=ref, ref_type=ref_type, img=img, **details)
                shots.append(shot)
                mine.append(shot)
                elapsed += d
            sec_scenes.append(dict(id=c["id"], pic=c["pic"], shots=mine))
        sections.append(dict(name=sec["name"], t0=round(sec["t0"], 1), secs=round(sec["secs"], 1),
                             start=sec["start"], end=sec["end"], scenes=sec_scenes))
    if set(LINKS) - shot_ids.keys():
        raise ValueError("참조 링크에 없는 샷이 지정돼 있습니다.")

    body = norm(SCRIPT.read_text(encoding="utf-8"))
    if norm(" ".join(s["text"] for s in shots)) != body:
        raise ValueError("샷의 읽는 문장을 이어 붙인 결과가 녹음 대본과 다릅니다.")
    pictures = [s for s in shots if not (s["mg"] or s["intro"])]
    if len({s["pic"] for s in pictures}) != len(pictures):
        raise ValueError("같은 그림 설명을 두 번 썼습니다.")
    mg_ids = [s["id"] for s in shots if s["mg"]]
    return dict(title=conti["title"], shots=len(shots), scenes=len(scenes), splits=len(SPLITS),
                total=conti["total"], total_mmss=conti["total_mmss"], avg=round(conti["total"] / len(shots), 1),
                drawn=sum(bool(s["img"]) for s in pictures), new=sum(not s["img"] for s in pictures), pictures=len(pictures),
                mg=len(mg_ids), mg_ids=mg_ids, intro=sum(s["intro"] for s in shots), intro_pictures=9,
                reused=0, full=sum(s["comp"] == F for s in pictures), obj=sum(s["comp"] == O for s in pictures),
                timing=TIMING, notes=NOTES, sections=sections)


def write_markdown(data):
    lines = [
        f"# 먹는마음 2편 · 「{data['title']}」 샷 리스트",
        "",
        f"[화면 콘티](../storyboard/콘티.md)의 {data['scenes']}장면을 4초에 1컷 기준으로 나눴습니다. 샷의 읽는 문장을 이어 붙이면 [녹음 대본](../내레이션_녹음용.txt) 본문과 같습니다. [생성 스크립트](make_shots.py)",
        "",
        f"**{data['shots']}샷 · 약 {data['total_mmss']} · 평균 {data['avg']:.1f}초 · 새로 그릴 그림 {data['new']}장 · 모션그래픽 {data['mg']}샷 · 첫 인사 {data['intro']}샷**",
        "",
        f"본편 그림은 {data['pictures']}장(화면 가득 {data['full']}장, 종이 위 오브제 {data['obj']}장)입니다. 첫 인사의 편별 오브제 {data['intro_pictures']}장은 5단계에서 따로 준비합니다.",
        "",
        "## 정한 것",
        "",
        "| 항목 | 기준 |",
        "|---|---|",
        *(f"| {label} | {text} |" for label, text in NOTES),
        "",
        "## 구간별 시간",
        "",
        "| 구간 | 시간 | 길이 | 장면 | 샷 |",
        "|---|---|---|---|---|",
    ]
    for sec in data["sections"]:
        count = sum(len(c["shots"]) for c in sec["scenes"])
        lines.append(f"| {sec['name']} | {sec['start']}–{sec['end']} | {sec['secs']:.1f}초 | {len(sec['scenes'])} | {count} |")
    for sec in data["sections"]:
        count = sum(len(c["shots"]) for c in sec["scenes"])
        lines.extend([
            "", f"## {sec['name']} · {sec['start']}–{sec['end']} · {count}샷", "",
            "| 샷 | 장면 | 시간 | 읽는 문장 | 그림 출처 | 화면 | 구성 | 주홍 | 움직임·전환 | 소리 | 화면 글자 |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ])
        for c in sec["scenes"]:
            for s in c["shots"]:
                scene = s["scene"] if s["part"] == "1/1" else f"{s['scene']} ({s['part']})"
                lines.append(f"| {s['id']} | {scene} | {s['start']}–{s['end']} ({s['dur']:.1f}초) | {s['text']} | {s['src_label']} | {s['pic']} | {s['comp']} | {s['accent']} | {s['motion']} | {s['sound']} | {s['screen'] or '—'} |")
    (HERE / "샷리스트.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    conti = json.loads((REVIEW / "conti.json").read_text(encoding="utf-8"))
    data = build_shots(conti)
    write_markdown(data)
    write_json(REVIEW / "shots.json", data)
    print(f"{data['scenes']}장면 · {data['shots']}샷 · {data['total']:.1f}초 · 새로 그릴 그림 {data['new']}장")
    print("모션그래픽 " + ", ".join(data["mg_ids"]))
    print("샷의 읽는 문장을 이은 결과와 녹음 대본 일치")
