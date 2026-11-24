# VERIFY.exe — 교안·보고서 최신화 팩트체크 에이전트

> 낡은 교안·보고서를 넣으면 **어디가 언제 틀렸고 무엇으로 고쳐야 하는지**를 출처 링크·발행일과 함께 돌려주는 에이전트.
> 대화창 챗봇이 아니라, 수정 제안 리포트(`report.html`·`report.md`)와 근거 파일(`evidence.json`)이 떨어지는 실행 도구입니다.

`VERIFY.exe` 는 이름입니다. Windows 실행 파일이 아니라 **Python CLI + Streamlit 웹 화면**입니다.

Liner .EXE-THON 2026 예선 출품작 · 주제 "직접 겪은 업무 문제를 해결하는 AI 에이전트"

---

## 실행 3단계

```powershell
# 1) 설치 (Python 3.11+)
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2) API 키 — 코드에 적지 않고 .env 에서만 읽습니다 (심사 시 운영팀 키로 교체)
copy .env.example .env      # 그리고 .env 의 LINER_API_KEY= 뒤에 키 입력

# 3) 실행 — 가상 교안 24쪽 검수 → outputs/mock_lecture_2024/
python -m app.main run samples/mock_lecture_2024.md
```

macOS/Linux 는 `source .venv/bin/activate`, `cp .env.example .env` 로 바꾸면 됩니다.

| 다른 실행 방법 | 명령 |
| --- | --- |
| 웹 화면 (입력 → 진행 로그 → 결과 카드) | `streamlit run ui/streamlit_app.py` |
| 키 없이 재현 (동봉한 2026-11-24 실측 응답으로) | `python -m app.main run samples/mock_lecture_2024.md --offline-cache` |
| 저가 모드 (판정 모델 고정, 약 1/5 비용) | `python -m app.main run 문서.md --model openai/gpt-6-luna` |
| Claim 미리보기만 (검색 비용 0) | `python -m app.main run 문서.pdf --dry-run` |
| 잔액 확인 (무료 엔드포인트) | `python -m app.main balance` |
| 테스트 (키 없이, 가짜 API) | `python -m pytest -q` |

입력: `.md` `.txt` `.pdf`(텍스트 PDF). 주요 옵션: `--as-of 2026-11-24`(검수 기준일), `--max-claims 40`, `--no-knowledge`, `--no-scholar`, `--concurrency 4`.

---

## Liner API를 쓰는 기능

**Liner Model API(Router)와 Search API(Web·Premium Data·Scholar)를 둘 다 핵심 기능에 씁니다.** 모든 호출은 [`app/liner.py`](app/liner.py) 한 곳을 거칩니다.

| 기능 | Liner API | 호출 위치 | 하는 일 |
| --- | --- | --- | --- |
| ① 검증 대상 추출·분류 | `POST /chat/completions` (`liner-gpt-router-1.0`) | [app/claims.py:57](app/claims.py) | 블록 20개씩 묶어 "시간이 지나면 틀릴 수 있는 사실 문장"만 고르고 6종(법규·수치·제도·도구 버전·URL·일정)으로 분류, 문장별 검색어 생성 |
| ② 웹 근거 수집 | `POST /tools/search/web` (`include_knowledge:false`) | [app/verify.py:50](app/verify.py) | Claim별 검색 → `title·url·date·description`을 근거로 저장. 숫자가 필요 없으므로 Premium Data 를 꺼서 **$1/1,000건** |
| ③ 수치 직접 대조 | `POST /tools/search/web` (`include_knowledge:true`) | [app/verify.py:54](app/verify.py) | 금리·환율·주가 같은 시장 수치는 짧은 영어 구문으로 **Premium Data 정형 표(columns/rows)** 를 받아 원문 숫자와 직접 비교 |
| ④ 학술 근거 | `POST /tools/search/scholar` | [app/verify.py:45](app/verify.py) | "연구에 따르면 ~%" 류는 원논문·발행연도·인용수로 확인. **2 req/s** 제한을 별도 세마포어로 지킴 |
| ⑤ 판정·수정안 | `POST /chat/completions` (`liner-gpt-router-1.0`) | [app/verify.py:86](app/verify.py) | 검색 발췌만 보고 유효/변경됨/확인불가 판정 + 최소 수정안. JSON 강제, temperature 0 |
| ⑥ 잔액 확인 | `GET /credits/balance` | [app/liner.py](app/liner.py) `balance()` | 실행 시작 시 1회(무료), 리포트 로그에 기록 |

### 실호출로 확인하고 코드에 반영한 Liner API 동작

| 실측 사실 | 코드에서 한 일 |
| --- | --- |
| `include_knowledge` 는 snake_case 로 보내야 꺼짐. 2026-11-11부터 기본 ON(카멜케이스는 무시되고 $2 과금) | 모든 웹 검색에 `include_knowledge` 를 명시 (`liner.py`) |
| knowledge 표는 한국어 긴 검색어에는 거의 안 붙고, 짧은 영어 구문(`South Korea central bank policy rate`)에 붙음 (2026-11-24) | 추출 단계에서 `knowledge_query`(영어)를 따로 만들어 수치 Claim만 Premium Data 호출 |
| `max_results` 범위 초과(99)에도 400이 아니라 200 응답 | 클라이언트에서 1~20 클램프 (`clamp_max_results`) |
| 오류 본문 `{error:{code,message,retryable}}`, 같은 502도 재시도 불가일 수 있음 | 상태 코드가 아니라 `retryable` 로 재시도 판단, `Retry-After` 준수, 401·402 즉시 중단 |
| `results[].date` 가 `null` 인 경우가 흔함 | `null` 을 발행일로 승격하지 않음 → 원칙 3 |
| `routing_strategy` 는 `liner-*-router` 모델에만 허용(Gateway 직접 모델은 400) | 라우터 모델일 때만 전송 |
| Router 응답의 `model` 필드에 실제 응답 모델이 옴(`gpt-6.1-sol` 등) | 모델별 토큰 단가로 비용을 계산해 `run.log` 에 기록 |

---

## 어떻게 동작하나 — 4단계 파이프라인

```
문서 → S1 파싱·청킹 → S2 검증 대상 추출(Router) → S3 근거 수집(Search) + 판정(Router) + 결정표 → S4 리포트
       ingest.py        claims.py                    verify.py · rules.py                          report.py
```

**판정 원칙 3가지 — 코드로 강제합니다.**

1. **자동 반영은 없다.** 모든 수정은 제안이고, `evidence.json` 의 `human_review.status` 로 사람이 승인합니다.
2. **모르면 '확인불가'.** 근거가 부족하거나 엇갈리면 그럴듯하게 메우지 않습니다.
3. **출처 없는 판정은 버린다.** `CHANGED` 는 출처 URL+발행일(또는 출처기관+`dataAsOf` 가 있는 Premium Data 표)을 인용해야 합니다. pydantic 스키마 검증에서 막습니다([app/models.py](app/models.py)).

LLM 판정 뒤에 결정론 결정표([app/rules.py](app/rules.py) `decide`)를 한 번 더 통과합니다.

| 조건 | 최종 판정 |
| --- | --- |
| CHANGED 인데 시점 있는 출처 없음 | 확인불가 (원칙 3) |
| CHANGED 인데 A등급 1개도, 독립 출처 2개도 없음 | 확인불가 |
| VALID 인데 A·B등급(공식·공공·학술) 근거 없음 | 확인불가 |
| 신뢰도 < 0.6 | 확인불가 (근거는 부록에 남김) |

근거 등급: A 정부·규제기관·제품 공식(0.90) · B 공공기관·학술(0.80) · C 언론·로펌·컨설팅(0.65) · D 블로그·커뮤니티(0.40, 단독 근거 금지).
신뢰도 = 등급 기본값 + 0.05×(독립 출처 2개 이상) − 0.20×(근거가 6개월 넘게 오래됨), 상한 0.95.

URL 은 검색 없이 HEAD 요청 2회로 판정합니다(404/410 → 변경됨, 비용 0).

---

## 실측 결과 (2026-11-24, 실제 Liner API 호출)

가상 교안 [`samples/mock_lecture_2024.md`](samples/mock_lecture_2024.md)(24쪽) → 결과 전문은 [`examples/live_run_2026-11-24/`](examples/live_run_2026-11-24/report.md)

| 항목 | 값 |
| --- | --- |
| 검증 대상 | 10건 — **변경 3 · 유효 0 · 확인불가 7** |
| 소요 | 50초 |
| Liner 호출 | 16회 (Router 11 · Web 4 · Premium 1 · Scholar 0, 나머지는 캐시) · $0.0818 (약 109원) |

| # | 원문 | 판정 | 근거 |
| --- | --- | --- | --- |
| C-01 | 현재 OpenAI의 최신 최상위 모델은 GPT-4 Turbo(128K) | 변경됨(보완) | openai.com, 2026-10-07 (A) |
| C-03 | 한국은행 기준금리는 3.50% | **변경됨 → 3.00%(2026년 10월)** | Liner Premium Data · BIS 표(dataAsOf 2026-10-01, A) + bok.or.kr 공식 페이지(A) |
| C-08 | 자료실 링크 | 변경됨 (404) | HTTP HEAD 2회 |
| C-09 | GPT-4o API 요금 100만 토큰당 5달러 | 확인불가 | LLM은 "$2.50으로 변경"이라 했지만 근거가 D등급뿐 → 결정표가 하향 |
| C-06 | 데이터 3법 2020-08-05 시행 | 확인불가 | 로펌·뉴스(C·D)만 확인 → 공식 근거 없음 |

확인불가 7건은 숨기지 않고 리포트의 '사람 확인 필요' 목록으로 넘깁니다. C-09처럼 **LLM이 그럴듯한 답을 냈어도 근거 등급이 낮으면 버리는 것**이 이 도구의 핵심 동작입니다.

### 비용 (실측 단가 기준)

| 호출 | 실측 단가 |
| --- | --- |
| Web (`include_knowledge:false`) / Web+Premium / Scholar | $1 / $2 / $0.30 per 1,000건 |
| Router 추출 1회(블록 20개) / 판정 1회 — `liner-gpt-router-1.0` balanced | $0.0091 / $0.0064 (응답 모델 gpt-6.1-sol·terra) |
| 같은 작업 — 저가 모드 `openai/gpt-6-luna` | $0.0006 / $0.00045 |

| 문서 | 기본 모드 | 저가 모드 |
| --- | --- | --- |
| 가상 교안 24쪽(10건) — 실측 | $0.07~0.08 (약 100원) | $0.012 + 검색 (약 30원) |
| 실무 문서 120문장 — 실측 단가로 환산 | **약 $1.0 (약 1,300원)** | **약 $0.21 (약 280원)** |

`run.log`·리포트의 Router 비용은 응답 모델별 토큰 단가로 계산한 **추정치**이고, 청구 기준은 `GET /credits/usage` 입니다. 2026-11-24 대조 결과 추정치가 청구액보다 최대 15%쯤 낮게 나왔습니다. 그래서 위 '약 1,300원'은 실제 청구 기준으로 1,500원 안팎까지 볼 수 있습니다.

저가 모드는 같은 샘플에서 추출 건수가 줄고(10 → 8) GPT-4 Turbo 변경을 놓쳤습니다. 그래서 기본값은 라우터(품질)로 두고, 대량 재검수용으로 저가 모드를 둡니다. `routing_strategy=cost` 는 라우터가 여전히 상위 모델로 보내 절감이 작았습니다($0.062 vs $0.082).

> 기획 단계(11/16)에 적었던 "문서 1건 200~350원"은 Router를 저가 모델로 가정한 값이었습니다. 실제 실행으로 다시 재서 위 표로 고쳤습니다.

---

## 폴더 구조

```
verify-exe/
├─ app/                 # 파이프라인 (CLI 와 UI 가 같은 pipeline.run() 호출)
│  ├─ main.py           # CLI (typer)
│  ├─ pipeline.py       # 4단계 오케스트레이션, 진행 이벤트
│  ├─ ingest.py         # S1 MD·TXT·PDF(PyMuPDF) 파싱
│  ├─ claims.py         # S2 Claim 추출 (Router) + 원문 대조로 환각 문장 제거
│  ├─ verify.py         # S3 근거 수집(Search) + 판정(Router)
│  ├─ rules.py          # 근거 등급·신뢰도·결정표·URL 상태 (결정론)
│  ├─ report.py         # S4 report.md / report.html(오프라인 단일 파일) / evidence.json / run.log
│  ├─ liner.py          # Liner API 클라이언트: 캐시(7일)·재시도·비용 원장
│  ├─ models.py         # pydantic 스키마 (원칙 3 강제)
│  └─ prompts/          # extract.md, judge.md
├─ ui/streamlit_app.py  # 웹 3화면
├─ samples/mock_lecture_2024.md   # 직접 만든 가상 교안
├─ examples/            # 2026-11-24 실측 결과 + 오프라인 재현용 응답 캐시
├─ tests/               # 가짜 Liner API(httpx.MockTransport)로 16개 테스트
├─ scripts/check_samples.py       # 개인정보 패턴·금지어 스캔
└─ demo/                # 데모 영상 생성기 (아래)
```

## 데모 영상 다시 만들기

영상의 실행·결과 장면은 실제 `evidence.json`·`run.log` 로 그립니다(정답 하드코딩 없음).

```powershell
python demo/build_data.py outputs/mock_lecture_2024   # 실행 결과 → demo/data.js
python demo/narration.py                              # 내레이션 + 자막 타이밍 (Liner Gateway TTS)
python demo/render.py                                 # → dist/VERIFY-exe_demo.mp4 (ffmpeg·playwright 필요)
```

내레이션은 Liner Gateway 의 `google/gemini-3.8-flash-tts`(목소리 Charon)로, 배경음은 `google/lyria-3-clip-preview` 로 만들었습니다.
목소리는 TTS 12종을 같은 대본으로 비교해 골랐습니다 — 받아쓰기(ElevenLabs Scribe) 정확도와 청취 평가(Gemini 3.1 Pro) 결과는 [docs/voice-bakeoff.md](docs/voice-bakeoff.md).

브라우저로 `demo/video.html` 을 열면 실시간으로 재생됩니다(`?t=90` 으로 특정 시점).

---

## 데이터 규정 준수

- 시연 문서는 **직접 만든 가상 교안**입니다. 회사 내부 문서·영업비밀·고객 정보·개인정보를 쓰지 않았습니다. 등장 기관은 공개된 실명 공공기관·기업뿐이고, 인물·사례는 없습니다.
- `python scripts/check_samples.py` — 전화번호·이메일·주민번호·카드번호·API 키 모양을 스캔해 0건이어야 제출합니다. 발주처명 같은 금지어는 저장소에 올라가지 않는 `scripts/forbidden_terms.txt` 에 적어 함께 검사합니다.
- API 키는 `.env` 에서만 읽고 코드·리포트·로그·캐시에 남기지 않습니다(`tests/test_pipeline.py::test_key_never_written`).

## 기존 결과물과 이번 대회 기간 중 새로 만든 부분

| 구분 | 내용 | 시기 |
| --- | --- | --- |
| 기존 결과물 | **없음.** 기존 코드를 가져오지 않았습니다. | — |
| 기간 내 신규 — 기획 | 기획서, 기능 명세서 v0.9.1, Liner API 교차 검증(실호출 17회) | 2026-11-12 ~ 11-16 |
| 기간 내 신규 — 구현 | 이 저장소의 모든 코드(`app/`, `ui/`, `tests/`, `scripts/`, `demo/`), 가상 교안, 실측 실행 | 2026-11-24 |

개발 참여자는 신청서에 등록한 팀원뿐입니다.

## 한계와 다음 단계

- 이번 샘플에서 확인불가 비율이 높습니다(7/10). 한국 법령은 검색 발췌에 시행일이 잘 안 잡히고, 공식 페이지는 `date` 가 비는 경우가 많기 때문입니다. 다음 단계로 법령 Claim은 국가법령정보센터 본문을 직접 열어 시행일을 대조할 계획입니다.
- 스캔 PDF(OCR), HWPX·DOCX 입력, 승인분 자동 반영(`--apply`), 월 1회 자동 재검수(최신화 구독)는 로드맵입니다.
