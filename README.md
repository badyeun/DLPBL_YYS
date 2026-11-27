# UnderTone · 사이기억

**대화 속에 흩어진 기억을 연결해, 지금 하고 싶은 말을 돕는 AI 채팅 어시스턴트.**

친구의 생일이나 취향, 함께 세웠던 약속처럼 대화에 필요한 정보는 지난 메시지 속에 흩어져 있습니다. UnderTone은 이전 대화에서 기억을 추출하고, 사용자가 작성 중인 메시지와 관련된 정보를 찾아 답변 후보를 추천합니다. 사용자는 추천을 참고해 직접 대화를 이어갈 수 있습니다.

## 주요 기능

- **대화 기억 관리:** 완료된 메시지에서 기억을 추출해 Chroma 벡터 저장소에 저장합니다.
- **상황에 맞는 검색:** 현재 작성 중인 메시지를 바탕으로 사실, 인물·관계, 대화 맥락에 관련된 기억을 검색합니다.
- **답변 생성과 근거 검증:** 현재 대화만 활용한 후보와 검색 기억을 활용한 후보를 생성합니다. 근거가 부족한 답변은 재생성하고, 검증에 계속 실패하면 반환하지 않습니다.
- **후보 평가:** LLM이 카테고리별 후보를 평가해 표시할 답변을 선택합니다.
- **로컬 채팅 UI:** 메시지·이미지 저장, 이전 대화 조회, 입력이 멈췄을 때 추천 요청을 지원합니다.

## 동작 흐름

```text
완료된 대화 → 기억 추출 → Chroma에 저장
                              ↓
작성 중인 메시지 → 관련 기억 검색 → 답변 생성 → 근거 검증 → 후보 평가 → 추천 표시
```

Python, LangChain, OpenAI, Upstage Solar, Chroma를 사용하며, 웹 UI는 HTML·CSS·JavaScript와 Python HTTP 서버로 구성합니다.

## 시작하기

Python 3.12 이상 환경에서 레포 루트를 기준으로 실행합니다.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

`.env`에 API 키를 입력합니다.

```dotenv
OPENAI_API_KEY=발급받은_OpenAI_키
UPSTAGE_API_KEY=발급받은_Upstage_키
ANSWER_VERIFIER_PROVIDER=upstage
ANSWER_VERIFIER_MODEL=solar-pro3
```

OpenAI는 기억 처리·임베딩·답변 생성에, Upstage는 기본 후보 평가에 사용합니다. 평가기도 OpenAI로 사용하려면 provider를 `openai`, model을 `gpt-5-nano`로 바꾸세요. 실제 모델 호출에는 API 사용 비용이 발생합니다.

백엔드를 실행합니다.

```bash
python python_backend/app.py --host 127.0.0.1 --port 8001
```

별도 터미널에서 같은 가상환경을 활성화하고 웹 서버를 실행합니다.

```bash
python front_end/server.py --host 127.0.0.1 --port 8000
```

<http://127.0.0.1:8000>에서 사용할 수 있습니다.

## 프로젝트 구조

```text
python_backend/
  app.py                 HTTP API 서버
  undertone.py           검색·생성·평가 파이프라인
  memory_rag/            기억 추출 및 벡터 검색
  answer_generator.py    답변 생성 및 근거 검증
  answer_verifier.py     후보 점수 평가 및 선택
front_end/               로컬 채팅 웹 UI·메시지 저장
tests/                 단위·통합 테스트
  fixtures/              6개 주제의 JSON 예제와 보고서
data/                    로컬 대화·벡터 DB 저장 위치
docs/
  final/                 발표 슬라이드·결과보고서·시연 영상
  architecture/          API와 시스템 설계 기록
  planning/              기획서와 UI 초안
  history/               이전 개발 문서
run_pipeline.py          JSONL 입력으로 검색·생성 실행
```

[발표자료와 시연 영상](docs/final/README.md) · [통합 기록과 검증 범위](docs/REPOSITORY.md)

## 테스트 및 실행 범위

```bash
python -m unittest discover -s tests -v
```

답변 생성·근거 검증 테스트는 FakeLLM을 사용하고, 파이프라인 연결 테스트는 외부 서비스를 모킹합니다. 실제 API를 통한 전체 실행은 별도 키 설정과 정상적인 Chroma 설치가 필요합니다.

현재 개발 환경에는 Chroma 네이티브 모듈 설치 문제가 있고, 기존 JSONL adapter 테스트에 필요한 원본 JSONL 데이터도 누락되어 있어 전체 테스트가 통과하는 상태는 아닙니다. `tests/fixtures/`의 JSON 예제는 해당 JSONL과 형식이 다릅니다. 의존성 버전은 아직 잠겨 있지 않습니다.

로컬 연구용 프로토타입으로 인증·배포 기능은 제공하지 않습니다. 실제 대화, 첨부 이미지, 벡터 DB와 `.env`는 Git에서 제외됩니다. `docs/architecture/`와 `docs/history/`는 개발 당시 기록으로 현재 코드와 차이가 있을 수 있습니다.
