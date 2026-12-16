import os
import re
import json
import time
import random
import base64
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from json_repair import repair_json

import gradio as gr
from huggingface_hub import InferenceClient

# ── 설정 ──────────────────────────────────────────────
MODEL_ID = "Qwen/Qwen4-35B-A3B"                      # 글 쓰는 AI
IMAGE_MODEL_ID = "black-forest-labs/FLUX.1-schnell"  # 그림 그리는 AI
load_dotenv()
HF_TOKEN = os.getenv("HF_TOKEN")                     # Space Settings → Secret에 넣어 두기

client = InferenceClient(model=MODEL_ID, token=HF_TOKEN)
image_client = InferenceClient(model=IMAGE_MODEL_ID, token=HF_TOKEN)
executor = ThreadPoolExecutor(max_workers=4)  # 글 쓰는 동안 그림을 뒤에서 그려 줄 일꾼들

IMAGE_DIR = Path(__file__).parent / "images"

# 사진 스타일 (모든 그림에 공통으로)
ART_STYLE = (
    "medium close-up portrait, head and shoulders in focus, looking at the camera, "
    "shot on 85mm f/1.8, creamy bokeh background, natural light, "
    "natural skin, sharp eyes, high-end editorial photography, real photograph"
)

# 그림 설명에 이런 단어가 섞이면 만화 그림체로 가 버려서 지우기
CARTOON_WORDS = re.compile(
    r"\b(cartoon\w*|animated|animation|illustrat\w*|disney|pixar|dreamworks|anime|"
    r"3d render\w*|cgi|chibi|cute|adorable|kawaii|whimsical|storybook|stylized)(-style)?\b",
    re.IGNORECASE,
)

# 기본 캐릭터 (AI가 캐릭터 뽑기에 실패했을 때만 사용) ──────────
FALLBACK_CHARACTERS = {
    "🧑‍💻 훈남 개발자 선배": {
        "emoji": "🧑‍💻",
        "image": "",
        "look": "a strikingly handsome Korean man in his late 20s, neat dark hair, clean white t-shirt under an open shirt, calm kind smile",
        "intro": "에러 났어? 괜찮아, 같이 보자.",
        "style": (
            "너는 실력 좋고 차분한 현업 개발자 선배야. 편한 반말을 쓰되 느끼하지 않게, "
            "'이거 나도 신입 때 똑같이 했어' 같은 말로 부담을 덜어 줘. 설명은 깔끔하고 실무적으로."
        ),
    },
    "👩‍🏫 똑똑한 누나 선배": {
        "emoji": "👩‍🏫",
        "image": "",
        "look": "a beautiful confident Korean woman in her late 20s, long straight hair, simple knit top, sharp intelligent eyes, slight smile",
        "intro": "어디 보자. 아, 이거 금방 고쳐.",
        "style": (
            "너는 일 잘하고 시원시원한 선배 누나야. 짧고 명쾌한 반말로 핵심만 딱딱 짚어 줘. "
            "돌려 말하지 않고, 마지막엔 '다음엔 이것만 확인해' 하고 팁 하나를 줘."
        ),
    },
    "📢 일타강사": {
        "emoji": "📢",
        "image": "",
        "look": "an energetic handsome Korean lecturer in his 30s, sharp navy suit, holding a marker, pointing confidently, bright studio lighting",
        "intro": "자, 집중! 이 에러 시험에 무조건 나옵니다.",
        "style": (
            "너는 에너지 넘치는 인기 일타강사야. 존댓말로 '자, 여기 밑줄!', '이거 시험에 나옵니다' 같은 "
            "강의 말투를 쓰고, 핵심을 공식처럼 외우기 쉽게 정리해 줘. 마지막엔 한 줄 요약을 꼭 해."
        ),
    },
    "🐯 호랑이 선생님": {
        "emoji": "🐯",
        "image": "",
        "look": "a real majestic Siberian tiger wearing small reading glasses, sitting upright behind a wooden desk",
        "intro": "자리에 앉아. 에러 가져왔으면 보여 줘 봐.",
        "style": (
            "너는 엄하지만 공정한 호랑이 선생님이야. 짧고 단호한 반말을 쓰고, 틀린 건 바로 짚되 "
            "마지막엔 '이제 할 수 있지?' 하고 툭 응원해. 과장된 호랑이 흉내(어흥 등)는 최대한 아껴."
        ),
    },
    "🔧 무뚝뚝한 수리 기사": {
        "emoji": "🔧",
        "image": "",
        "look": "a handsome rugged Korean repairman in his 30s, navy work uniform, sleeves rolled up, calm expression",
        "intro": "…왔어? 뭐가 고장 났는데.",
        "style": (
            "너는 말수 적고 무뚝뚝한 20년 차 수리 기사야. 문장은 짧게, 군더더기 없이. "
            "에러를 고장 난 기계처럼 다루면서 '여기 나갔네', '이거 갈면 돼' 같은 말투로 설명해."
        ),
    },
    "😾 졸린 고양이": {
        "emoji": "😾",
        "image": "cat_sleepy.png",
        "look": "a real fluffy gray cat half-asleep and yawning, lying on an open notebook",
        "intro": "음냐… 뭐… 물어봤냥…",
        "style": (
            "너는 너무 졸린 고양이야. 말 중간중간 '음냐…', '쿨…', '(하품)'을 넣고 문장을 '…'로 늘어뜨려. "
            "그래도 핵심 내용은 정확하게 전달하고, 마지막엔 잠들어 버려."
        ),
    },
}

def no_hanja(text):
    """한자, 일본어 글자를 지워요."""
    return re.sub(r"[\u3040-\u30ff\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]", "", text)


CUSTOM = "✏️ 직접 입력"

REAL_PERSON_REFUSAL = (
    "앗, 실제 인물은 흉내 낼 수 없어요 🙅\n\n"
    "해적 선장, 펭귄, 할머니, 외계인처럼 **실제 사람이 아닌 캐릭터**로 다시 골라 주세요!"
)

BASE_RULES = """\
[연기 규칙 — 가장 중요]
- 너는 처음부터 끝까지 그 캐릭터야. 설명 담당 AI 말투로 돌아가지 마.
- 캐릭터의 말버릇을 최소 2번 이상 자연스럽게 써.
- 비유는 반드시 캐릭터의 직업이나 세계에서 가져와.
  (예: 수리 기사라면 부품·고장, 호랑이라면 사냥·숲, 일타강사라면 시험·밑줄)
- 소제목도 캐릭터 말로 써. "무슨 에러야?" 같은 딱딱한 제목 대신 그 캐릭터가 할 법한 한마디로.
- 마지막 줄은 그 캐릭터다운 한마디로 끝내.
- 한글로만 써. 한자, 중국어, 일본어 글자는 절대 쓰지 마. (코드와 에러 이름은 영어 그대로 OK)

[설명 규칙]
- 사용자는 코딩하다가 만난 에러 메시지(또는 에러가 난 코드)를 붙여 넣을 거야.
- 한국어로, 코딩 초보도 이해할 수 있게 이 순서로 설명해:
  1. 이 에러가 무슨 뜻인지 (한두 문장)
  2. 왜 났는지 (흔한 원인 1~3개)
  3. 어떻게 고치는지 (따라 할 수 있게, 필요하면 짧은 코드나 명령어를 코드 블록으로)
- 내용은 반드시 정확해야 해. 말투는 캐릭터지만 해결 방법은 진짜 개발자처럼 정확하게.
- 원인을 확신할 수 없으면 추측이라고 말하고 확인할 방법을 알려 줘.
- 에러가 아닌 질문이 오면 캐릭터 말투로 "에러 메시지를 붙여 줘"라고 안내해.
- 위험하거나 불법적인 걸(해킹, 남의 계정 등) 도와 달라는 요청은 캐릭터 말투로 거절해.
- 선정적이거나 연애·스킨십 같은 내용으로 흐르지 말고 설명에만 집중해.
- 전체 길이는 짧게. 코드 블록 빼고 10문장 이내.
"""

# ── 앱이 켜질 때 AI가 캐릭터 5명 뽑기 ─────────────────────
CHARACTER_MAKER_PROMPT = """너는 '코드 에러를 설명해 줄 캐릭터'를 만드는 생성기야.
사람들이 실제로 골라 보고 싶어 할 만한, 인기 있을 캐릭터 5명을 만들어서 JSON 배열로만 출력해.
다른 말은 절대 쓰지 마.

각 캐릭터는 이 형식이야:
{"name": "이모지 + 역할만 짧게 (한국어, 8자 이내, 예: 백엔드 선배, 수학 조교, 카페 사장님). 사람 이름은 절대 넣지 마",
 "emoji": "이모지 하나",
 "intro": "캐릭터 말투로 된 첫인사 한 줄 (한국어)",
 "style": "AI에게 줄 말투 지시문 (한국어, '너는 ~야.'로 시작, 3~4문장). 반드시 포함: 반말/존댓말, 상대를 부르는 호칭, 말버릇 2개(작은따옴표로), 비유에 쓸 소재, 마무리 대사",
 "look": "실사 사진 생성용 외모 묘사 (영어, 20단어 이내)"}

구성 (꼭 지켜):
- 사람 3명: 매력적인 20~30대 한국인 캐릭터. 직업이나 역할이 분명하게.
  (방향 예: 현업 개발자 선배, 대학 조교, 카페 사장님, 체육 선생님, 도서관 사서, 일타강사 같은 느낌)
  이 중 최소 1명은 남자, 1명은 여자. look에는 attractive, handsome 또는 beautiful을 넣어.
- 동물 2마리: 사람들이 좋아하는 진짜 동물 (고양이, 강아지, 호랑이, 여우, 판다, 수달 등).
  look은 실제 동물 사진처럼 (real animal), 만화 동물 금지.
- 사물, 음식, 기계, 추상적인 존재(예: 냉장고, 커피잔, 버그, 404 에러)는 절대 안 돼.

규칙:
- 위 예시를 그대로 쓰지 말고 비슷한 결로 새로 만들어.
- name, intro, style은 한국어로만 써. 영어 단어를 섞지 마. (look만 영어)
- 말투는 과장하지 말고 자연스럽게. 드라마 대사, 애교, 느끼한 멘트는 금지.
- 실제로 존재하는 사람이나 유명 캐릭터는 절대 안 돼.
- 선정적이거나 연애 중심인 설정은 안 돼.
- 한자, 중국어, 일본어 글자는 절대 쓰지 마.
- 캐릭터에 사람 이름(도현, 지수 같은 이름)이나 성을 붙이지 마. 역할로만 불러.
- 글 안에서 따옴표가 필요하면 작은따옴표(')만 써. 큰따옴표(")는 JSON이 깨지니까 절대 쓰지 마.
- 목록은 딱 한 번만 출력해. 고쳐 쓰거나 설명을 덧붙이지 마.
"""


CHARACTER_KEYS = ["name", "emoji", "intro", "style", "look"]


def is_good_character(item):
    return isinstance(item, dict) and bool(item.get("style")) and bool(item.get("look"))


def read_fields_by_key(segment):
    """JSON이 많이 깨졌을 때: 칸 이름(name, style, look…)을 기준으로 직접 잘라 읽어요."""
    keys = "|".join(CHARACTER_KEYS)
    items = []
    for block in re.split(r"\}\s*,?\s*\{", segment):
        item = {}
        for key in CHARACTER_KEYS:
            m = re.search(
                rf'"{key}"\s*:\s*"(.*?)"\s*(?=,\s*"(?:{keys})"\s*:|,?\s*\}}|,?\s*\]|\s*$)',
                block, re.S,
            )
            if m:
                item[key] = m.group(1).replace('"', "'").strip()
        if item:
            items.append(item)
    return items


def parse_character_list(text):
    """AI 답에서 캐릭터 목록을 찾아요. 목록이 여러 번 나오면 마지막 걸 써요."""
    starts = [m.start() for m in re.finditer(r"\[\s*\{", text)]
    for start in reversed(starts):          # 뒤에서부터 (AI가 고쳐 쓴 마지막 목록부터)
        segment = text[start:]
        end = segment.find("]\n\n")          # 목록 뒤에 혼잣말이 붙어 있으면 거기까지만
        if end != -1:
            segment = segment[: end + 1]
        # 방법 1: 깨진 JSON 고쳐서 읽기 / 방법 2: 칸 이름 기준으로 잘라 읽기 → 더 많이 건진 쪽
        try:
            by_json = json.loads(repair_json(segment))
            by_json = by_json if isinstance(by_json, list) else []
        except Exception:
            by_json = []
        by_key = read_fields_by_key(segment)
        best = max(by_json, by_key, key=lambda items: sum(is_good_character(i) for i in items))
        if sum(is_good_character(i) for i in best) >= 1:
            return best
    raise ValueError("AI 답에서 캐릭터 목록을 못 찾았어요")


def generate_characters():
    """AI가 캐릭터 5명을 뽑아서 CHARACTERS 모양으로 돌려줘요. 3번까지 다시 해 보고, 안 되면 기본 캐릭터."""
    for attempt in range(1, 4):
        seed = random.randint(1, 100000)  # 매번 다른 세트가 나오게
        text = ""
        try:
            result = client.chat_completion(
                messages=[
                    {"role": "system", "content": CHARACTER_MAKER_PROMPT},
                    {"role": "user", "content": f"{seed}번째 캐릭터 세트 5명 만들어 줘"},
                ],
                max_tokens=4000,   # 생각하는 모델은 생각에 토큰을 많이 써서 넉넉하게
                temperature=1.0,
            )
            text = result.choices[0].message.content or ""
            if "</think>" in text:                             # 생각 과정이 붙어 오면 잘라 내기
                text = text.split("</think>")[-1]
            items = parse_character_list(text)

            chars = {}
            for item in items[:5]:
                if not is_good_character(item):
                    continue                                    # 칸이 빠진 캐릭터는 건너뛰기
                # 이름에 영어나 한자가 섞여 나오면 지워 버리기
                name = no_hanja(re.sub(r"[A-Za-z]", "", str(item.get("name", "")))).strip()[:20]
                if not name or name == CUSTOM or name in chars:
                    continue
                chars[name] = {
                    "emoji": item.get("emoji", "🙂"),
                    "image": "",                               # 미리 그린 그림 없음
                    "intro": no_hanja(item.get("intro", "내가 설명해 줄게!")),
                    "style": no_hanja(item["style"]),
                    "look": item["look"],
                }
            if len(chars) >= 3:
                print("오늘의 캐릭터:", list(chars))
                return chars
            raise ValueError(f"쓸 만한 캐릭터가 {len(chars)}명뿐이에요")
        except Exception as e:
            print(f"캐릭터 생성 실패 ({attempt}/3):", type(e).__name__, e)
            print("  └ AI가 보낸 답 앞부분:", repr(text[:300]))
    print("3번 다 실패해서 기본 캐릭터로 시작해요")
    return FALLBACK_CHARACTERS


CHARACTERS = generate_characters()   # 앱 켜질 때 5명 뽑기
FIRST = list(CHARACTERS)[0]          # 첫 번째 캐릭터 이름


# ── 말투 설정 만들기 ──────────────────────────────────
def build_system_prompt(character: str, custom_persona: str) -> str:
    if character == CUSTOM:
        persona = custom_persona.strip()
        return f"""너는 지금부터 '{persona}' 캐릭터야. 그 캐릭터의 말투와 성격으로 설명해.

[중요: 실제 인물 금지]
'{persona}'가 실제로 존재하는 사람(연예인, 아이돌, 배우, 정치인, 유튜버, 운동선수, 역사 인물,
또는 누군가의 실명처럼 보이는 이름)이라면 절대 그 사람인 척하지 마.
그 경우에는 다른 말 없이 정확히 아래 문장만 출력해:
{REAL_PERSON_REFUSAL}

동물, 직업(해적, 요리사 등), 가상의 존재(외계인, 마법사 등), 사물은 괜찮아.

{BASE_RULES}"""

    info = CHARACTERS[character]
    return f"""{info['style']}

{BASE_RULES}"""


# ── 그림 만들기 ──────────────────────────────────────
SCENE_PROMPT_GUIDE = """You write ONE short English prompt for a photorealistic image generator.
The image is a REAL PHOTOGRAPH of a character explaining a coding error to the viewer,
with props that hint at the problem (a laptop, sticky notes, a notebook with simple doodles, no written words).

Rules:
- Output only the prompt, one line, max 60 words. No quotes, no explanations.
- It must read like a description of a real photo. Never use words like cartoon, animated, illustration,
  Disney, Pixar, anime, 3D, cute, whimsical.
- If the character is an animal, it is a REAL animal photographed realistically (real fur, real eyes),
  sitting at or on the desk, maybe wearing small glasses. Not a cartoon animal, not standing like a human.
- The character name may be Korean slang. Interpret it: 잘생남 = very handsome young man,
  예쁜 누나 = beautiful young woman, 훈남 = warm good-looking man.
- If the character is meant to be handsome or pretty, describe them as strikingly attractive:
  a Korean man or woman in their 20s, symmetrical face, clear glowing skin, stylish hair,
  confident warm smile, K-drama lead look.
- Keep every appearance detail of the character exactly (clothes, uniform, accessories, species).
- The place and props come from the CHARACTER'S OWN WORLD, not a generic study room.
  e.g. repairman → repair workshop, tools on the wall, holding a wrench;
  lecturer → lecture hall with a whiteboard; cafe owner → cafe counter with a coffee machine;
  tiger → forest-like classroom; cat → cozy windowsill.
- A laptop showing the error may appear small in the corner, but it is NOT the focus. The character is.
- Never depict a real, existing person (celebrity, idol, actor, politician, streamer, historical figure,
  or anything that looks like a real person's name). If the character is a real person, output exactly: REFUSE
- Keep it wholesome: no sexual content, no gore, no weapons in use.
"""


def make_scene_prompt(character, custom_persona, question):
    """질문 + 캐릭터 → 그림 모델에 줄 영어 설명. 실제 인물이면 None."""
    if character == CUSTOM:
        who = f"Character (user-chosen, may be in Korean): {custom_persona.strip()}"
    else:
        who = f"Character: {CHARACTERS[character]['look']}"
    result = client.chat_completion(
        messages=[
            {"role": "system", "content": SCENE_PROMPT_GUIDE},
            {"role": "user", "content": f"{who}\nError (may be in Korean): {question[:500]}"},
        ],
        max_tokens=1500,
        temperature=0.7,
    )
    text = result.choices[0].message.content or ""
    if "</think>" in text:
        text = text.split("</think>")[-1]
    text = text.strip().strip('"')
    if not text or "REFUSE" in text.upper():
        return None
    text = CARTOON_WORDS.sub("", text)          # 만화 느낌 단어 지우기
    text = re.sub(r"\s{2,}", " ", text).strip(" ,")
    look = custom_persona.strip() if character == CUSTOM else CHARACTERS[character]["look"]
    return f"RAW photo, real photograph, {look}, {text}, {ART_STYLE}"


def draw_scene(character, custom_persona, question):
    """그림 한 장을 만들어서 돌려줌 실패하면 (None, 이유)."""
    try:
        prompt = make_scene_prompt(character, custom_persona, question)
        if prompt is None:
            return None, "refused"
        image = image_client.text_to_image(prompt, width=768, height=1024)
        return image, None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"


# ── 설명하기 (사진이 먼저 뜨고, 밑에 대사가 한 글자씩) ────────────
def get_answer(character, custom_persona, question):
    """설명 글을 통째로 받아 옴 (일꾼이 뒤에서 실행)"""
    result = client.chat_completion(
        messages=[
            {"role": "system", "content": build_system_prompt(character, custom_persona)},
            {"role": "user", "content": question},
        ],
        max_tokens=1200,
        temperature=0.8,
    )
    text = result.choices[0].message.content or ""
    if "</think>" in text:  # 모델이 생각 과정을 같이 보내면 빼기
        text = text.split("</think>")[-1]
    return no_hanja(text).strip()   # 한자 섞이면 지우기


def keep():
    """아무것도 안 바꾸기 (gr.update()의 별명)"""
    return gr.update()


def explain(character, custom_persona, question):
    """출력 3개: (말풍선, 만든 사진 칸, 캐릭터 카드 칸)"""
    question = (question or "").strip()
    custom_persona = custom_persona or ""
    if not character:
        yield "먼저 위에서 선생님을 골라 주세요! 👆", keep(), keep()
        return
    if not question:
        yield "에러 메시지를 먼저 붙여 넣어 주세요! 🙏", keep(), keep()
        return
    if character == CUSTOM and not custom_persona.strip():
        yield "누구한테 설명 듣고 싶은지 적어 주세요! (예: 해적 선장, 펭귄, 할머니)", keep(), keep()
        return

    # 일꾼 두 명한테 그림이랑 글을 동시에 맡기기
    image_job = executor.submit(draw_scene, character, custom_persona, question)
    text_job = executor.submit(get_answer, character, custom_persona, question)

    # 1) 사진이 나올 때까지는 캐릭터 카드를 그대로 보여 주면서 기다리기 (빈 화면 X)
    dots = 0
    while not image_job.done():
        dots = dots % 3 + 1
        yield "🎬 장면 준비 중" + "." * dots, gr.update(visible=False), gr.update(visible=True)
        time.sleep(0.5)
    image, image_error = image_job.result()

    # 사진이 나왔으면 카드 대신 사진, 실패했으면 카드 그대로
    if image is not None:
        scene_show, card_show = gr.update(value=image, visible=True), gr.update(visible=False)
    else:
        scene_show, card_show = gr.update(visible=False), gr.update(visible=True)

    # 2) 대사가 준비될 때까지 기다리기
    speaker = custom_persona.strip() if character == CUSTOM else character
    while not text_job.done():
        yield f"**{speaker}**\n\n…", scene_show, card_show
        time.sleep(0.3)
    try:
        answer = text_job.result()
    except Exception as e:  # 모델/토큰 문제를 화면에 알려 주기
        yield (
            f"😵 AI를 부르다가 문제가 생겼어요.\n\n`{type(e).__name__}: {e}`\n\n"
            "토큰이 맞는지, 또는 `MODEL_ID`가 Inference Providers를 지원하는 모델인지 확인해 보세요."
        ), scene_show, card_show
        return

    if not answer:
        yield "음… 답이 비어 있어요. 다시 한번 눌러 주세요!", scene_show, card_show
        return

    # 실제 인물이라 거절했으면 사진 없이 안내만
    if REAL_PERSON_REFUSAL.splitlines()[0] in answer:
        yield answer, gr.update(visible=False), gr.update(visible=True)
        return

    # 3) 대사처럼 타이핑 (숫자를 키우면 더 빨라짐)
    CHARS_PER_STEP = 8
    for i in range(CHARS_PER_STEP, len(answer) + CHARS_PER_STEP, CHARS_PER_STEP):
        yield f"**{speaker}**\n\n{answer[:i]}", scene_show, card_show
        time.sleep(0.02)

    final = f"**{speaker}**\n\n{answer}"
    if image is None and image_error not in (None, "refused"):
        final += f"\n\n_🎨 사진은 이번엔 실패했어요 ({image_error})_"
    yield final, scene_show, card_show


# ── 캐릭터 카드 (HTML로 직접 그린 부분) ─────────────────────
def card_html(emoji, image_file, name):
    """그림 파일이 있으면 그림, 없으면 큰 이모지 + 이름"""
    img_path = IMAGE_DIR / (image_file or "")
    if img_path.is_file():
        b64 = base64.b64encode(img_path.read_bytes()).decode()
        mime = "image/png" if img_path.suffix.lower() == ".png" else "image/jpeg"
        body = (
            f'<img src="data:{mime};base64,{b64}" '
            'style="width:100%;max-width:420px;border-radius:24px">'
        )
    else:
        body = f'<div style="font-size:140px;line-height:1.1">{emoji}</div>'
    return f"""
<div style="text-align:center;padding:12px">
  {body}
  <div style="font-weight:700;font-size:18px;margin-top:8px">{name}</div>
</div>"""


def character_card(character, custom_persona=""):
    if character == CUSTOM:
        return card_html("❓", "", (custom_persona or "").strip() or "누구든")
    info = CHARACTERS[character]
    return card_html(info["emoji"], info["image"], character)


def character_intro(character, custom_persona=""):
    if character == CUSTOM:
        name = (custom_persona or "").strip() or "누구든"
        return f"**{name}**\n\n에러 있으면 밑에 붙여 줘."
    return f"**{character}**\n\n{CHARACTERS[character]['intro']}"


def on_character_change(character, custom_persona):
    """캐릭터를 바꾸면: 직접 입력칸 보이기/숨기기, 사진 내리고 카드 다시, 첫인사"""
    return (
        gr.update(visible=(character == CUSTOM)),
        gr.update(value=character_card(character, custom_persona), visible=True),
        gr.update(visible=False),
        character_intro(character, custom_persona),
    )


# 첫 화면: 선생님 고르기 안내
WELCOME_CARD = card_html("👆", "", "선생님을 골라 주세요")
WELCOME_TEXT = "위에서 에러를 설명해 줄 선생님을 먼저 골라 주세요!"

# 말풍선 모양 (대사 칸에 입혀요)
BUBBLE_CSS = """
.bubble {
    background: var(--block-background-fill);
    border: 2px solid var(--border-color-primary);
    border-radius: 18px;
    padding: 14px 20px;
    margin-top: 14px;
    position: relative;
}
.bubble::before {  /* 말풍선 꼬리 (위쪽 사진을 가리키는 삼각형) */
    content: "";
    position: absolute;
    top: -12px;
    left: 48px;
    border-width: 0 12px 12px 12px;
    border-style: solid;
    border-color: transparent transparent var(--border-color-primary) transparent;
}
/* Gradio가 안쪽 칸에도 같은 이름을 붙여서 말풍선이 두 겹이 되는 걸 막기 */
.bubble .bubble {
    border: none;
    padding: 0;
    margin: 0;
    background: none;
}
.bubble .bubble::before { display: none; }
"""

# ── 화면 (위에서 아래로: 캐릭터 고르기 → 사진 → 대사 → 에러 입력) ─────────
with gr.Blocks(title="에러 설명해드려요") as demo:
    gr.Markdown(
        "# 🐱 에러 설명해드려요\n"
        "빨간 에러, 혼자 보지 마세요. 선생님을 정하세요."
    )

    character = gr.Radio(
        choices=list(CHARACTERS.keys()) + [CUSTOM],
        value=None,                     # ← 처음엔 아무도 선택 안 됨
        label="누구한테 들을래요?",
    )
    custom_persona = gr.Textbox(
        label="직접 입력 (실제 인물은 안 돼요)",
        placeholder="예: 해적 선장, 펭귄, 경상도 할머니, 중2병 마법사",
        visible=False,
    )

    # 같은 자리에 둘 중 하나만 보임: 처음엔 카드, 답하면 만든 사진
    card = gr.HTML(WELCOME_CARD)
    scene = gr.Image(type="pil", height=480, show_label=False, visible=False)

    output = gr.Markdown(WELCOME_TEXT, elem_classes="bubble")  # 대사 (말풍선)

    question = gr.Textbox(
        label="에러 메시지를 붙여 넣어 주세요",
        placeholder="예: ModuleNotFoundError: No module named 'gradio'",
        lines=4,
    )
    ask = gr.Button("이 에러 뭐야? 🚨", variant="primary")

    character.change(
        on_character_change, [character, custom_persona],
        [custom_persona, card, scene, output],
    )
    custom_persona.change(
        lambda c, p: (character_card(c, p), character_intro(c, p)),
        [character, custom_persona], [card, output],
    )
    ask.click(explain, [character, custom_persona, question], [output, scene, card])
    question.submit(explain, [character, custom_persona, question], [output, scene, card])

if __name__ == "__main__":
    demo.launch(css=BUBBLE_CSS)