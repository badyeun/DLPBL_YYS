# filesys_mageger.py 모듈 계약 보고서

## 1. 담당 역할

`filesys_mageger.py`는 **기억관리 에이전트** 담당 모듈입니다.

팀원이 나중에 구현해야 할 실제 기능:

- 오늘 날짜 JSONL 대화 파일 읽기
- 신규 메시지/현재 입력에서 관계 기억 후보 추출
- 기존 기억 생성·갱신·완료·만료 처리
- 현재 입력과 관련 있는 단기/장기 기억 검색
- 검색 결과에 원문 근거 메시지 ID 부착

현재 구현은 실제 파일 검색/RAG 없이 더미 dictionary만 반환합니다.

> 파일명은 `agent.md` 요구사항의 `filesys_mageger.py` 철자를 그대로 사용합니다.

## 2. 주요 진입점

```python
from filesys_mageger import get_context

context = get_context(payload)
```

또는 클래스 직접 사용:

```python
from filesys_mageger import FileSysManager

context = FileSysManager().invoke(payload)
```

## 3. 입력 형식

`get_context(payload)`는 웹 서버가 Python 백엔드 `/recommendations`로 보낸 payload를 그대로 받습니다.

```json
{
  "draft": "민지야 생일때 뭐하고싶다 햇었지? 아 근ㄷ",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1",
    "conversation_date": "2026-07-13",
    "anchor_message_index": 12,
    "day_file": "data/2026/07/13/2026-07-13.jsonl",
    "debounce_ms": 5000
  },
  "recent_messages": []
}
```

## 4. 입력 필드 설명

| 필드 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `draft` | string | 예 | 사용자가 아직 전송하지 않은 현재 입력 문장. |
| `k` | number | 아니오 | 최종 카테고리별 추천 개수. 기억 검색 수 조절에도 참고 가능. 기본 `2`, 최대 `10`. |
| `metadata.session_id` | string | 예 | 현재 1:1 채팅 세션 ID. |
| `metadata.conversation_date` | string | 예 | 현재 대화 날짜 `YYYY-MM-DD`. |
| `metadata.anchor_message_index` | number/null | 아니오 | 현재 입력이 이어지는 기준 메시지 index. |
| `metadata.day_file` | string | 아니오 | 오늘 대화 JSONL 파일 경로. 실제 구현 시 읽을 수 있음. |
| `metadata.debounce_ms` | number | 아니오 | 웹 입력 디바운스 시간. 기억관리에는 보통 참고 정보. |
| `recent_messages` | array | 아니오 | 웹/백엔드가 추가로 넘길 수 있는 최근 메시지 원문 배열. 현재는 비어 있어도 됨. |

## 5. 출력 형식

```json
{
  "ok": true,
  "agent_id": "filesys-manager-dummy",
  "module": "filesys_mageger",
  "current_input": {
    "draft": "민지야 생일때 뭐하고싶다 햇었지? 아 근ㄷ",
    "draft_length": 23,
    "session_id": "default-1to1",
    "conversation_date": "2026-07-13",
    "anchor_message_index": 12
  },
  "short_term_context": {
    "summary": "최근 대화 맥락 더미 요약입니다.",
    "recent_messages": [],
    "source": "dummy_recent_context"
  },
  "retrieved_memories": [
    {
      "memory_id": "mem-dummy-1",
      "category": "fact",
      "content": "'민지야 생일때...'와 관련된 사실·사건 더미 기억 1",
      "status": "active",
      "confidence": "dummy",
      "importance": 0.5,
      "evidence_message_ids": ["dummy-message-1"],
      "mentioned_at": "2026-07-13",
      "source": "filesys_mageger_dummy"
    }
  ],
  "memory_updates": [
    {
      "action": "noop",
      "reason": "현재 단계는 팀원 계약 정의용 더미라 실제 기억 파일을 수정하지 않습니다."
    }
  ],
  "generated_at": "2026-07-13T00:00:00+00:00"
}
```

## 6. 출력 필드 설명

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `ok` | boolean | 모듈 처리 성공 여부. 정상 출력이면 `true`. |
| `agent_id` | string | 이 모듈 구현체 ID. |
| `module` | string | 모듈명. 현재 `filesys_mageger`. |
| `current_input` | object | 현재 draft와 세션 메타데이터를 정리한 객체. |
| `short_term_context.summary` | string | 최근 대화 요약. 실제 구현에서는 최근 N개 메시지 기반. |
| `short_term_context.recent_messages` | array | 답변 생성 모듈이 참조할 수 있는 최근 원문 메시지. |
| `retrieved_memories` | array | 답변 생성 모듈로 넘길 검색 기억 배열. 핵심 출력. |
| `memory_updates` | array | 기억 저장소에 적용했거나 적용할 변경 기록. 현재는 `noop`. |
| `generated_at` | string | 이 모듈이 context를 만든 UTC 시각. |

## 7. `retrieved_memories` 항목 필드

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `memory_id` | string | 기억 고유 ID. 답변 생성/평가에서 근거 추적에 사용. |
| `category` | string | `fact`, `person_relation`, `conversation_state` 중 하나 권장. |
| `content` | string | 기억 내용. 사용자에게 그대로 노출될 수도 있으므로 단정/추론 구분 필요. |
| `status` | string | `active`, `completed`, `expired`, `conflicted` 등. |
| `confidence` | string | `explicit`, `observed`, `inferred`, `dummy` 등 근거 강도. |
| `importance` | number | 기억 중요도 점수. 0~1 권장. |
| `evidence_message_ids` | array | 이 기억을 뒷받침하는 원문 메시지 ID 목록. |
| `mentioned_at` | string | 해당 기억이 언급/갱신된 날짜. |
| `source` | string | 기억 출처 또는 저장소명. |

## 8. 다른 모듈과의 연결

이 모듈의 출력은 그대로 `create_answer.get_answer(payload, context)`의 두 번째 인자로 들어갑니다.

```python
context = get_context(payload)
answers = get_answer(payload, context)
```

즉, 담당자는 내부 구현을 LangGraph/RAG로 바꾸더라도 위 출력 필드 구조를 유지하면 전체 시스템이 계속 작동합니다.
