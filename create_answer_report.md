# create_answer.py 모듈 계약 보고서

## 1. 담당 역할

`create_answer.py`는 **답변 생성 에이전트** 담당 모듈입니다.

팀원이 나중에 구현해야 할 실제 기능:

- 현재 입력과 최근 대화 맥락으로 Context 기반 1차 후보 생성
- 현재 입력과 기억관리 에이전트의 검색 기억으로 RAG 기반 1차 후보 생성
- 후보별 사용한 기억 ID, 근거 메시지 ID, 불확실성 표시

이 모듈은 최종 선택/평가를 하지 않습니다. 최종 판단은 `answer_verifier.py`가 담당합니다.

## 2. 주요 진입점

```python
from create_answer import get_answer

answers = get_answer(payload, context)
```

또는 클래스 직접 사용:

```python
from create_answer import AnswerCreator

answers = AnswerCreator().invoke({
    "request": payload,
    "memory_context": context
})
```

## 3. 입력 형식

`get_answer(payload, context)`는 두 객체를 받습니다.

### 3.1 `payload`

웹 서버에서 들어온 원본 추천 요청입니다.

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

### 3.2 `context`

`filesys_mageger.get_context(payload)`의 출력입니다.

```json
{
  "ok": true,
  "current_input": {
    "draft": "민지야 생일때 뭐하고싶다 햇었지? 아 근ㄷ",
    "session_id": "default-1to1"
  },
  "short_term_context": {
    "summary": "최근 대화 맥락 요약",
    "recent_messages": []
  },
  "retrieved_memories": [
    {
      "memory_id": "mem-dummy-1",
      "category": "fact",
      "content": "생일 관련 더미 기억",
      "status": "active",
      "evidence_message_ids": ["dummy-message-1"]
    }
  ]
}
```

## 4. 출력 형식

```json
{
  "ok": true,
  "agent_id": "answer-creator-dummy",
  "module": "create_answer",
  "input_ref": {
    "session_id": "default-1to1",
    "conversation_date": "2026-07-13",
    "draft_length": 23,
    "memory_count": 3
  },
  "candidates": [
    {
      "candidate_id": "candidate-context-dummy",
      "candidate_type": "context_based",
      "used_inputs": ["draft", "short_term_context"],
      "short_reason": "현재 입력과 최근 대화 흐름만 사용한 더미 후보입니다.",
      "recommendations": {
        "context_based": [
          {
            "rank": 1,
            "category": "context_based",
            "text": "[최근 대화맥락기반 추천 후보 더미 1] ...",
            "confidence": 0.5,
            "source": "create_answer_context_dummy"
          }
        ]
      },
      "used_memory_ids": [],
      "evidence_message_ids": [],
      "uncertainty": "dummy_no_real_model"
    },
    {
      "candidate_id": "candidate-rag-dummy",
      "candidate_type": "rag_based",
      "used_inputs": ["draft", "retrieved_memories"],
      "short_reason": "기억관리 에이전트가 준 검색 기억을 사용한 더미 후보입니다.",
      "recommendations": {
        "fact_based": [],
        "person_based": []
      },
      "used_memory_ids": ["mem-dummy-1"],
      "evidence_message_ids": ["dummy-message-1"],
      "uncertainty": "dummy_no_real_rag"
    }
  ],
  "retrieved_memories": [],
  "generated_at": "2026-07-13T00:00:00+00:00"
}
```

## 5. 출력 필드 설명

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `ok` | boolean | 모듈 처리 성공 여부. |
| `agent_id` | string | 답변 생성 모듈 구현체 ID. |
| `module` | string | 모듈명. 현재 `create_answer`. |
| `input_ref` | object | 입력 payload/context의 요약 참조 정보. |
| `candidates` | array | 평가 모듈로 넘길 1차 후보 배열. 반드시 1개 이상. 현재는 2개. |
| `retrieved_memories` | array | 생성 시 참조한 기억 배열을 평가 모듈에도 전달하기 위한 복사본. |
| `generated_at` | string | 후보 생성 시각. |

## 6. 후보 객체 필드 설명

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `candidate_id` | string | 후보 고유 ID. 평가 모듈의 선택/통합 기록에 사용. |
| `candidate_type` | string | `context_based` 또는 `rag_based`. |
| `used_inputs` | array | 후보 생성에 사용한 입력 종류. |
| `short_reason` | string | 후보 생성 방식 요약. |
| `recommendations` | object | 카테고리별 추천 문구 배열. |
| `used_memory_ids` | array | 후보가 사용한 기억 ID. Context 후보는 보통 빈 배열. |
| `evidence_message_ids` | array | 후보를 뒷받침하는 원문 메시지 ID. |
| `uncertainty` | string | 불확실성 또는 제한사항. |

## 7. 카테고리 규칙

최종 웹 UI는 아래 3개 카테고리를 기대합니다.

| 카테고리 | 생성 주체 권장 | 설명 |
| --- | --- | --- |
| `context_based` | Context 후보 | 최근 대화 흐름 기반 추천. |
| `fact_based` | RAG 후보 | 명시적 사실/사건 기억 기반 추천. |
| `person_based` | RAG 후보 | 인물/관계 이해 기반 추천. |

`answer_verifier.py`가 여러 후보의 카테고리별 추천을 병합해 최종 형식으로 만듭니다.
