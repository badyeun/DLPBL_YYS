# UnderTone 구현 결과 보고서

## 구현 목표

`agent.md` 요구사항에 따라 로컬 환경에서 동작하는 JSON 기반 동적 채팅 시스템의 최소 아키텍처를 구현했습니다.

- 웹 프런트엔드 서버: `front_end/`
- Python 더미 백엔드 서버: `python_backend/`
- 채팅 데이터 저장 파일시스템: `data/`
- API 실행 문서: `api.md`

이번 단계의 우선순위는 UI 완성도가 아니라 **웹 서버 ↔ 디스크 JSONL ↔ Python 서버** 사이의 데이터 계약과 호출 흐름입니다.

## 구현 파일

| 경로 | 역할 |
| --- | --- |
| `front_end/server.py` | 정적 웹 UI 제공, 메시지 저장 API, 페이지네이션 API, Python 백엔드 프록시 호출. |
| `front_end/message_store.py` | `data/YYYY/MM/DD/YYYY-MM-DD.jsonl` 저장, 일자별 페이지네이션, 이미지 파일 저장. |
| `front_end/static/index.html` | 로컬 채팅 UI. |
| `front_end/static/style.css` | 카카오톡식 채팅 화면 및 3열 추천 패널 스타일. |
| `front_end/static/app.js` | 메시지 로드/전송, 스크롤 기반 이전 페이지 로드, 입력 디바운스 추천 호출. |
| `python_backend/app.py` | Python HTTP API 서버. |
| `python_backend/undertone.py` | 더미 클래스 `UnderTone`과 2개 use case 함수. |
| `tests/test_message_store.py` | 저장소/페이지네이션/이미지 저장/더미 백엔드 단위 테스트. |
| `api.md` | 실행 스크립트, curl 예시, JSON 필드 설명. |

## 서버 동작 구조

```text
브라우저 UI
  ├─ GET /api/messages?limit=30
  │    └─ front_end/message_store.py가 data/YYYY/MM/DD/*.jsonl에서 필요한 페이지만 로드
  ├─ POST /api/messages
  │    ├─ 오늘 JSONL 파일에 메시지 append
  │    └─ Python backend POST /memory/update 호출
  └─ POST /api/recommendations
       └─ Python backend POST /recommendations 호출

Python backend
  └─ UnderTone
       ├─ update_rag_filesystem(): "RAG파일시스템업데이트완료" 더미 응답
       └─ recommend_from_draft(): 세 카테고리별 k개 더미 추천 응답
```

## 저장 디렉터리 형식

요구사항의 `data/{년도}/{월}/{일}` 규칙을 다음처럼 구체화했습니다.

```text
data/2026/07/13/2026-07-13.jsonl
```

- 최소 저장 단위: 하루
- 하루 파일 형식: JSON Lines (`.jsonl`)
- 한 줄: 메시지 1개
- 이미지: 같은 일자 폴더의 `assets/`에 파일 저장

이미지 저장 예:

```text
data/2026/07/13/assets/2026-07-13-000001-1a2b3c4d.png
```

## 메시지 JSON 데이터 형식

```json
{
  "schema_version": 1,
  "type": "message",
  "id": "2026-07-13-000001-1a2b3c4d",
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

### 필드 상세 설명

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `schema_version` | number | 예 | 메시지 저장 스키마 버전. 현재 `1`. |
| `type` | string | 예 | 레코드 타입. 현재 `message`. |
| `id` | string | 예 | 날짜 + 일별 index + UUID 일부로 구성한 메시지 고유 ID. |
| `session_id` | string | 예 | 1:1 채팅 세션 식별자. 현재 `default-1to1`. |
| `conversation_date` | string | 예 | `YYYY-MM-DD`. 파일 파티션 기준 날짜. |
| `index` | number | 예 | 하루 파일 내부 메시지 순번. 1부터 증가. |
| `created_at` | string | 예 | 웹 서버 저장 시각 ISO-8601. |
| `sender.id` | string | 예 | 발신자 ID. 기본 `user_a`, `user_b`. |
| `sender.display_name` | string | 예 | 화면 표시 이름. |
| `sender.role` | string | 예 | `local` 또는 `remote`. UI 말풍선 방향 결정. |
| `content.text` | string | 조건부 | 텍스트 메시지 본문. 이미지 단독 전송 시 빈 문자열 가능. |
| `content.image` | object/null | 조건부 | 이미지 첨부 정보. 없으면 `null`. |
| `meta.source` | string | 예 | 메시지 생성 주체. 현재 `front_end_web`. |
| `meta.client_created_at` | string/null | 아니오 | 브라우저가 전달한 클라이언트 생성 시각. |

### 이미지 JSON 필드

```json
{
  "id": "img-2026-07-13-000001-1a2b3c4d",
  "mime_type": "image/png",
  "size_bytes": 12345,
  "original_name": "photo.png",
  "relative_path": "/local/path/data/2026/07/13/assets/2026-07-13-000001-1a2b3c4d.png",
  "url": "/media/2026/07/13/assets/2026-07-13-000001-1a2b3c4d.png"
}
```

| 필드 | 설명 |
| --- | --- |
| `id` | 이미지 레코드 ID. |
| `mime_type` | 브라우저가 보낸 MIME 타입. |
| `size_bytes` | 저장된 원본 이미지 바이트 크기. |
| `original_name` | 업로드한 원본 파일명. |
| `relative_path` | 로컬 디스크 저장 경로. |
| `url` | 웹 UI에서 이미지를 다시 불러오는 `/media/...` URL. |

## 페이지네이션 렌더링 구현

웹 UI는 초기 진입 시 최신 메시지 `limit=30`만 요청합니다.

```http
GET /api/messages?limit=30
```

응답의 `pagination.next_cursor`를 저장했다가 채팅 영역의 스크롤이 최상단 근처에 도달하면 이전 페이지를 요청합니다.

```http
GET /api/messages?limit=30&before_date=2026-07-13&before_index=10
```

서버는 날짜 파일 목록을 최신순으로 보면서 필요한 일자 JSONL만 읽고, 요청 개수만큼만 반환합니다. 브라우저는 받은 메시지를 기존 목록 앞에 prepend하고 스크롤 위치를 보정해서 카카오톡처럼 이전 대화가 자연스럽게 이어지게 했습니다.

## 디바운스 추천 호출 구현

- 기본 디바운스: 5000ms
- UI에서 하이퍼파라미터로 변경 가능
- 입력이 멈추면 `POST /api/recommendations` 호출
- 추천 결과는 3개 열로 표시
  - 사실 기반
  - 인물/관계 기반
  - 최근 대화 맥락 기반
- 각 열은 독립 스크롤 가능

현재 Python 백엔드는 실제 RAG/LLM 기능 없이 `k`개 더미 문구만 반환합니다.

## Python `UnderTone` 클래스

`python_backend/undertone.py`에는 요구사항대로 최소 기능 더미 클래스만 존재합니다.

```python
class UnderTone:
    def update_rag_filesystem(self, payload): ...
    def recommend_from_draft(self, payload): ...
```

### UseCase1: 파일시스템 관리

입력:

```json
{
  "metadata": {
    "session_id": "default-1to1",
    "conversation_date": "2026-07-13",
    "day_file": "data/2026/07/13/2026-07-13.jsonl",
    "message_event": "created"
  },
  "message": {
    "id": "2026-07-13-000001-demo",
    "index": 1,
    "content": {"text": "안녕", "image": null}
  }
}
```

출력 핵심:

```json
{
  "ok": true,
  "use_case": "filesystem_management",
  "message": "RAG파일시스템업데이트완료"
}
```

### UseCase2: 대화 내용 기반 추천

입력:

```json
{
  "draft": "민지야 생일때 뭐하고싶다 햇었지? 아 근ㄷ",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1",
    "conversation_date": "2026-07-13"
  }
}
```

출력:

```json
{
  "ok": true,
  "use_case": "conversation_recommendation",
  "k": 2,
  "recommendations": {
    "fact_based": [{"rank": 1, "category": "fact_based", "text": "..."}],
    "person_based": [{"rank": 1, "category": "person_based", "text": "..."}],
    "context_based": [{"rank": 1, "category": "context_based", "text": "..."}]
  }
}
```

## 검증 방법

```bash
python -m py_compile front_end/server.py front_end/message_store.py python_backend/app.py python_backend/undertone.py
python -m unittest discover -s tests -v
```

## 현재 제한사항

- 로그인, 사용자 관리, 멀티 세션 관리는 구현하지 않았습니다.
- Python 백엔드는 실제 RAG/장기기억 갱신 없이 더미 응답만 반환합니다.
- 영상 메시지는 요구사항 범위 밖이라 구현하지 않았습니다.
- 웹 서버와 Python 서버 모두 로컬 개발용 표준 라이브러리 HTTP 서버입니다. 운영 배포용이 아닙니다.
