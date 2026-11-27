# UnderTone / 사이기억 로컬 프로토타입

UnderTone은 1:1 채팅 중 사용자의 현재 입력을 바탕으로 **사실 기반**, **인물/관계 기반**, **최근 대화 맥락 기반** 추천 단서를 보여주는 로컬 프로토타입입니다.

현재 구현의 목적은 완성된 AI 기능이 아니라, 팀원들이 각자 맡을 Python agent 모듈을 독립적으로 개발할 수 있도록 **웹 서버 ↔ 디스크 JSONL ↔ Python 더미 백엔드 ↔ agent 모듈 간 API 계약**을 명확히 잡는 것입니다.

## 핵심 기능

- 로컬 웹 채팅 UI
- 1:1 사용자 채팅 및 이미지 첨부
- 채팅 메시지 디스크 저장
  - `data/YYYY/MM/DD/YYYY-MM-DD.jsonl`
- 서버 재시작 후 저장된 대화 로드
- 스크롤 상단 도달 시 이전 대화 페이지네이션 로드
- 입력이 일정 시간 멈추면 Python 백엔드 추천 API 호출
- 추천 결과를 3개 병렬 열로 표시
  - 사실 기반
  - 인물/관계 기반
  - 최근 대화 맥락 기반
- Python 내부 agent 더미 모듈 분리
  - `filesys_manager.py`
  - `create_answer.py`
  - `answer_verifier.py`

## 프로젝트 구조

```text
.
├── front_end/
│   ├── server.py                 # 로컬 웹 서버 / API 프록시
│   ├── message_store.py          # JSONL 디스크 저장 및 페이지네이션
│   └── static/
│       ├── index.html            # 채팅 UI DOM
│       ├── style.css             # UI/CSS
│       └── app.js                # 브라우저 이벤트/API 호출
├── python_backend/
│   ├── app.py                    # Python HTTP API 서버
│   ├── undertone.py              # agent 파이프라인 조정자
│   ├── filesys_manager.py        # 기억관리 에이전트 더미
│   ├── create_answer.py          # 답변 생성 에이전트 더미
│   └── answer_verifier.py        # 답변 평가 에이전트 더미
├── data/
│   └── .gitkeep                  # 실제 JSONL 데이터는 로컬 런타임에서 생성
├── tests/
│   └── test_message_store.py     # 저장/페이지네이션/agent 계약 테스트
├── api.md                        # API 실행 및 curl 예시
├── report.md                     # 전체 구현 보고서
├── web_report.md                 # DOM/CSS 구조 보고서
├── filesys_manager_report.md     # 기억관리 모듈 계약 문서
├── create_answer_report.md       # 답변 생성 모듈 계약 문서
├── answer_verifier_report.md     # 답변 평가 모듈 계약 문서
├── agent.md                      # 현재 구현 요구사항
└── 사이기억_시스템_아키텍처.md    # 시스템 아키텍처 설명
```

## 빠른 실행

이 프로젝트는 현재 Python 표준 라이브러리만 사용합니다. 별도 패키지 설치가 필요 없습니다.

### 1. Python 더미 백엔드 실행

```bash
python python_backend/app.py --host 127.0.0.1 --port 8001
```

### 2. 웹 프런트엔드 서버 실행

새 터미널에서 실행합니다.

```bash
PYTHON_BACKEND_URL=http://127.0.0.1:8001 python front_end/server.py --host 127.0.0.1 --port 8000
```

### 3. 브라우저 접속

```text
http://127.0.0.1:8000
```

## 데이터 저장 방식

채팅 메시지는 하루 단위 JSONL 파일에 저장됩니다.

```text
data/{년도}/{월}/{일}/{YYYY-MM-DD}.jsonl
예: data/2026/07/13/2026-07-13.jsonl
```

메시지 한 줄 예시:

```json
{
  "schema_version": 1,
  "type": "message",
  "id": "2026-07-13-000001-demo",
  "session_id": "default-1to1",
  "conversation_date": "2026-07-13",
  "index": 1,
  "created_at": "2026-07-13T09:00:00+09:00",
  "sender": {
    "id": "user_a",
    "display_name": "나",
    "role": "local"
  },
  "content": {
    "text": "민지야 생일 때 뭐하고 싶다 했었지?",
    "image": null
  },
  "meta": {
    "source": "front_end_web",
    "client_created_at": "2026-07-13T00:00:00.000Z"
  }
}
```

자세한 필드 설명은 [`api.md`](../architecture/api.md)와 [`report.md`](report.md)를 참고하세요.

## Python agent 더미 파이프라인

추천 API는 내부적으로 아래 흐름을 탑니다.

```python
context = get_context(payload)          # filesys_manager.py
answers = get_answer(payload, context)  # create_answer.py
verified = verify_answer(answers)       # answer_verifier.py
```

전체 데이터 흐름:

```text
웹 현재 입력
  ↓
filesys_manager.get_context()
  - 현재 입력 정리
  - 최근 대화 맥락 더미
  - 검색 기억 더미
  ↓
create_answer.get_answer()
  - Context 기반 후보 생성
  - RAG 기반 후보 생성
  ↓
answer_verifier.verify_answer()
  - 후보 병합/검증 더미
  - 최종 3개 카테고리 추천 반환
  ↓
웹 UI 3열 추천 패널
```

각 팀원은 아래 문서를 보면 자기 모듈의 입력/출력 계약만 이해하고 독립 구현을 시작할 수 있습니다.

- [`filesys_manager_report.md`](filesys_manager_report.md)
- [`create_answer_report.md`](create_answer_report.md)
- [`answer_verifier_report.md`](answer_verifier_report.md)

## 주요 API

### 메시지 저장

```bash
curl -X POST http://127.0.0.1:8000/api/messages \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "민지야 생일 때 뭐하고 싶다 했었지?",
    "sender": {"id": "user_a", "display_name": "나", "role": "local"}
  }'
```

### 메시지 페이지네이션 조회

```bash
curl 'http://127.0.0.1:8000/api/messages?limit=30'
```

### 추천 호출

```bash
curl -X POST http://127.0.0.1:8000/api/recommendations \
  -H 'Content-Type: application/json' \
  -d '{
    "draft": "민지야 생일때 뭐하고싶다 햇었지? 아 근ㄷ",
    "k": 4,
    "metadata": {"debounce_ms": 5000}
  }'
```

자세한 API 문서는 [`api.md`](../architecture/api.md)를 참고하세요.

## 웹 UI 구조 문서

추천 패널의 3개 독립 스크롤 열, DOM 구조, CSS 책임, JS 이벤트 연결은 [`web_report.md`](web_report.md)에 정리되어 있습니다.

추천 패널 DOM 핵심:

```text
#recommendPanel.recommend-panel
└─ .recommend-grid
   ├─ #factList.recommend-list
   ├─ #personList.recommend-list
   └─ #contextList.recommend-list
```

## 테스트

```bash
python -m py_compile front_end/server.py front_end/message_store.py python_backend/app.py python_backend/undertone.py python_backend/filesys_manager.py python_backend/create_answer.py python_backend/answer_verifier.py
python -m unittest discover -s tests -v
```

현재 검증 기준:

- 메시지 JSONL 저장
- 일자별 index 증가
- 페이지네이션 cursor 동작
- 이미지 data URL 저장
- Python agent 더미 파이프라인 계약
- `k=4` 추천 시 세 카테고리 각각 4개 반환

## 현재 제한사항

- 실제 RAG, LLM, LangGraph는 아직 구현하지 않았습니다.
- Python agent 모듈은 팀원 업무분담용 더미 계약입니다.
- 인증/로그인/배포 기능은 없습니다.
- 웹 서버와 Python 서버는 로컬 개발용 표준 라이브러리 HTTP 서버입니다.
- 실제 채팅 JSONL 데이터와 이미지 assets는 `.gitignore`로 제외됩니다.

## 참고 문서

- [`agent.md`](agent.md): 현재 작업 요구사항
- [`사이기억_시스템_아키텍처.md`](../architecture/사이기억_시스템_아키텍처.md): 전체 agent 시스템 아키텍처
- [`api.md`](../architecture/api.md): 실행 방법과 API 규격
- [`report.md`](report.md): 구현 결과 보고서
- [`web_report.md`](web_report.md): DOM/CSS 구조 보고서
