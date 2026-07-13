# UnderTone 로컬 API 실행 및 호출 문서

## 1. 서버 실행

의존성은 Python 표준 라이브러리만 사용합니다.

```bash
# 터미널 1: Python 더미 백엔드
python python_backend/app.py --host 127.0.0.1 --port 8001
```

```bash
# 터미널 2: 웹 프런트엔드 서버
PYTHON_BACKEND_URL=http://127.0.0.1:8001 python front_end/server.py --host 127.0.0.1 --port 8000
```

브라우저에서 접속:

```text
http://127.0.0.1:8000
```

## 2. 저장 파일시스템

메시지 최소 저장 단위는 하루입니다.

```text
data/{년도}/{월}/{일}/{YYYY-MM-DD}.jsonl
예: data/2026/07/13/2026-07-13.jsonl
```

이미지는 같은 날짜 디렉터리의 `assets/` 아래에 저장되고, 메시지 JSON에는 상대 URL이 기록됩니다.

```text
data/2026/07/13/assets/{message-id}.png
```

## 3. 메시지 JSONL 레코드 형식

각 줄은 독립 JSON 객체입니다.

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

### 필드 설명

| 필드 | 설명 |
| --- | --- |
| `schema_version` | 저장 스키마 버전. 현재 `1`. |
| `type` | 레코드 종류. 현재 메시지는 `message`. |
| `id` | 날짜, 일별 인덱스, 짧은 UUID로 만든 메시지 고유 ID. |
| `session_id` | 1:1 채팅 세션 ID. 현재 기본값 `default-1to1`. |
| `conversation_date` | 메시지가 저장된 날짜. 일 단위 파일 파티션 키. |
| `index` | 해당 날짜 JSONL 파일 안에서 1부터 증가하는 메시지 순번. |
| `created_at` | 웹 서버가 저장한 ISO-8601 전송 시각. |
| `sender.id` | `user_a` 또는 `user_b`. |
| `sender.display_name` | 화면 표시 이름. 기본값 `나`, `상대`. |
| `sender.role` | UI 정렬 기준. `local`은 오른쪽, `remote`는 왼쪽. |
| `content.text` | 메시지 본문. |
| `content.image` | 이미지가 없으면 `null`, 있으면 아래 이미지 객체. |
| `meta.source` | 저장 발생 주체. 현재 `front_end_web`. |
| `meta.client_created_at` | 브라우저가 보낸 클라이언트 기준 시각. |

이미지 객체 형식:

```json
{
  "id": "img-2026-07-13-000001-1a2b3c4d",
  "mime_type": "image/png",
  "size_bytes": 12345,
  "original_name": "photo.png",
  "relative_path": "/absolute/or/local/data/2026/07/13/assets/2026-07-13-000001-1a2b3c4d.png",
  "url": "/media/2026/07/13/assets/2026-07-13-000001-1a2b3c4d.png"
}
```

## 4. 웹 서버 API

### 4.1 상태 확인

```bash
curl http://127.0.0.1:8000/api/health
```

응답:

```json
{
  "ok": true,
  "service": "front_end",
  "python_backend_url": "http://127.0.0.1:8001"
}
```

### 4.2 메시지 전송 및 디스크 저장

메시지를 오늘 날짜 JSONL 파일에 저장하고 Python 백엔드 `/memory/update`를 호출합니다.

```bash
curl -X POST http://127.0.0.1:8000/api/messages \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "민지야 생일 때 뭐하고 싶다 했었지?",
    "sender": {"id": "user_a", "display_name": "나", "role": "local"},
    "client_created_at": "2026-07-13T00:00:00.000Z"
  }'
```

이미지 포함 예시에서는 `image.data_url`에 base64 data URL을 넣습니다.

```bash
curl -X POST http://127.0.0.1:8000/api/messages \
  -H 'Content-Type: application/json' \
  -d '{
    "text": "사진도 같이 보낼게",
    "image": {"name": "tiny.txt", "data_url": "data:image/png;base64,ZmFrZXBuZw=="},
    "sender": {"id": "user_a", "display_name": "나", "role": "local"}
  }'
```

### 4.3 메시지 페이지네이션 조회

최신 메시지 30개:

```bash
curl 'http://127.0.0.1:8000/api/messages?limit=30'
```

응답의 `pagination.next_cursor`로 이전 메시지 페이지를 조회합니다.

```bash
curl 'http://127.0.0.1:8000/api/messages?limit=30&before_date=2026-07-13&before_index=10'
```

응답 형식:

```json
{
  "ok": true,
  "messages": [],
  "pagination": {
    "limit": 30,
    "count": 0,
    "has_more": false,
    "next_cursor": null
  }
}
```

### 4.4 입력 멈춤 기반 추천 호출

웹 UI는 디바운스 시간 기본 5000ms 동안 입력 변화가 없으면 이 API를 호출합니다.

```bash
curl -X POST http://127.0.0.1:8000/api/recommendations \
  -H 'Content-Type: application/json' \
  -d '{
    "draft": "민지야 생일때 뭐하고싶다 햇었지? 아 근ㄷ",
    "k": 2,
    "metadata": {
      "requested_at": "2026-07-13T00:00:00.000Z",
      "debounce_ms": 5000
    }
  }'
```

웹 서버는 Python 백엔드 `/recommendations`에 다음 필드를 포함해 전달합니다.

| 필드 | 설명 |
| --- | --- |
| `draft` | 아직 전송하지 않은 현재 입력 문장. |
| `k` | 카테고리별 추천 개수. 현재 더미 구현 기본값은 `2`. |
| `metadata.session_id` | 현재 채팅 세션 ID. |
| `metadata.conversation_date` | 오늘 날짜. |
| `metadata.day_file` | 오늘 JSONL 파일 경로. |
| `metadata.debounce_ms` | 브라우저에서 설정한 디바운스 시간. |

## 5. Python 백엔드 API

### 5.1 상태 확인

```bash
curl http://127.0.0.1:8001/health
```

### 5.2 UseCase1: 장기기억/RAG 파일시스템 업데이트 더미

```bash
curl -X POST http://127.0.0.1:8001/memory/update \
  -H 'Content-Type: application/json' \
  -d '{
    "metadata": {
      "session_id": "default-1to1",
      "conversation_date": "2026-07-13",
      "day_file": "data/2026/07/13/2026-07-13.jsonl"
    },
    "message": {
      "id": "2026-07-13-000001-demo",
      "index": 1,
      "content": {"text": "안녕", "image": null}
    }
  }'
```

응답의 핵심 더미 메시지:

```json
{"message": "RAG파일시스템업데이트완료"}
```

### 5.3 UseCase2: 대화 내용 기반 추천 더미

```bash
curl -X POST http://127.0.0.1:8001/recommendations \
  -H 'Content-Type: application/json' \
  -d '{
    "draft": "민지야 생일때 뭐하고싶다 햇었지? 아 근ㄷ",
    "k": 2,
    "metadata": {"session_id": "default-1to1", "conversation_date": "2026-07-13"}
  }'
```

응답은 `recommendations.fact_based`, `recommendations.person_based`, `recommendations.context_based` 세 카테고리에 각각 `k`개 더미 문구를 담습니다.
