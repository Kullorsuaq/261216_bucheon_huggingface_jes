# 에러 설명해드려요

> 빨간 에러, 혼자 보지 마세요. **오늘의 선생님**이 대신 읽어 줍니다. 🐱
>
> 코드 에러 메시지를 붙여 넣으면 내가 고른 캐릭터가 그 캐릭터 말투로 에러를 쉽게 설명해 주고, 설명하는 장면을 실사 사진으로 만들어 보여 주는 Gradio 웹 앱입니다.

## 기능

- **오늘의 캐릭터 5명 자동 생성**: 앱이 켜질 때마다 AI가 서로 다른 캐릭터 5명(사람 3명 + 동물 2마리)을 새로 만듭니다. 생성에 실패하면 미리 준비한 기본 캐릭터로 시작합니다.
- **직접 입력 캐릭터**: 해적 선장, 펭귄, 경상도 할머니처럼 원하는 캐릭터를 직접 적을 수 있습니다. 실제 인물(연예인, 정치인 등)은 차단됩니다.
- **캐릭터 말투로 에러 설명**: 에러가 무슨 뜻인지 → 왜 났는지 → 어떻게 고치는지 순서로, 캐릭터의 말버릇과 비유를 살려 설명합니다.
- **설명 장면 사진 생성**: 캐릭터가 자기 세계(정비소, 강의실 등)에서 에러를 설명하는 장면을 실사 사진으로 만듭니다.
- **대사처럼 나오는 화면**: 사진이 먼저 뜨고, 그 아래 말풍선에 설명이 한 글자씩 타이핑되듯 나옵니다.
- **안전장치**: 사진 생성이 실패하면 빈 칸 대신 캐릭터 카드를 그대로 보여 주고, 답에 섞인 한자·일본어·영어 이름은 자동으로 지웁니다.

## 파일 구성

```
261216_bucheon_huggingface_jes/
├── app.py            # 앱 전체 코드 (캐릭터 생성, 에러 설명, 사진 생성, 화면)
├── requirements.txt  # 필요한 라이브러리 목록
├── README.md         # 이 문서
├── .env              # HF 토큰 (직접 만들기, 깃허브에 올리지 않음)
└── images/           # (선택) 캐릭터 카드에 쓸 그림 파일
```

## 설치

Python 3.10 이상에서 실행합니다.

```bash
# (선택) 가상환경 만들기
conda create -n llm python=3.11
conda activate llm

# 라이브러리 설치
pip install -r requirements.txt
```

`requirements.txt` 내용:

```
gradio
huggingface_hub
python-dotenv
json-repair
```

## HF 토큰 설정 (HF_TOKEN)

이 앱은 Hugging Face **Inference Providers**로 AI 모델을 호출하기 때문에 토큰이 꼭 필요합니다.

1. [huggingface.co](https://huggingface.co) 로그인 → **Settings → Access Tokens → Create new token**
2. 토큰 종류는 **Fine-grained**, 권한은 **Make calls to Inference Providers**에 체크
3. 만들어진 토큰(`hf_`로 시작)을 복사

**로컬에서 실행할 때**: `app.py`와 같은 폴더에 `.env` 파일을 만들고 아래처럼 적습니다.

```
HF_TOKEN=hf_여기에_내_토큰
```

**Hugging Face Spaces에 올릴 때**: Space의 **Settings → Variables and secrets → New secret**에서 이름 `HF_TOKEN`, 값에 토큰을 넣습니다.

## 실행

```bash
python app.py
```

터미널에 아래처럼 뜨면 브라우저에서 `http://127.0.0.1:7860`을 엽니다.

```
오늘의 캐릭터: ['🧑‍💻 백엔드 선배', ...]
* Running on local URL:  http://127.0.0.1:7860
```

**사용 방법**

1. 위에서 설명을 들을 선생님(캐릭터)을 고릅니다.
2. 아래 입력창에 에러 메시지를 붙여 넣고 **이 에러 뭐야? 🚨** 버튼을 누릅니다.
3. 장면 사진이 뜨고, 그 아래 말풍선에 캐릭터의 설명이 나옵니다.

## 동작 흐름도 (Flowchart)

```mermaid
flowchart TD
    A[앱 실행] --> B[AI가 오늘의 캐릭터 5명 생성<br/>Qwen4]
    B -->|성공| C[캐릭터 5명으로 시작]
    B -->|3번 실패| D[기본 캐릭터로 시작]
    C --> E[사용자가 캐릭터 선택]
    D --> E
    E --> F[에러 메시지 입력 + 버튼 클릭]
    F --> G{실제 인물인가?}
    G -->|예| H[거절 안내 표시]
    G -->|아니오| I[일꾼 2명에게 동시에 작업 맡기기]
    I --> J[설명 글 생성<br/>Qwen4 + 캐릭터 말투]
    I --> K[사진 설명 만들기<br/>Qwen4] --> L[사진 생성<br/>FLUX]
    L -->|성공| M[캐릭터 카드 대신 사진 표시]
    L -->|실패| N[캐릭터 카드 그대로 표시]
    M --> O[말풍선에 설명 타이핑]
    N --> O
    J --> O
```

## 실행 화면

<!-- 실행 화면 캡처를 images 폴더에 넣고 아래 경로를 맞춰 주세요 -->

| 첫 화면 | 에러 설명 화면 |
|---|---|
| ![첫 화면](images/start.PNG) | ![에러 설명 화면](images/description.PNG) |

## 사용 모델

모든 모델은 Hugging Face **Inference Providers**를 통해 호출합니다.

| 용도 | 모델 | 설명 |
|---|---|---|
| 캐릭터 생성, 에러 설명, 사진 설명 만들기 | [`Qwen/Qwen4-35B-A3B`](https://huggingface.co/Qwen/Qwen4-35B-A3B) | 한국어로 캐릭터를 만들고, 캐릭터 말투로 에러를 설명하고, 사진 생성용 영어 설명을 씁니다. |
| 장면 사진 생성 | [`black-forest-labs/FLUX.1-schnell`](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | 캐릭터가 에러를 설명하는 장면을 실사 사진으로 만듭니다. |

모델을 바꾸고 싶으면 `app.py` 위쪽의 `MODEL_ID`, `IMAGE_MODEL_ID`를 수정하면 됩니다.
