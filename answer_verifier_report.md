# answer_verifier.py 모듈 계약 보고서

## 1. 담당 역할

`answer_verifier.py`는 **답변 평가 에이전트** 담당 모듈입니다.

팀원이 나중에 구현해야 할 실제 기능:

- Context 기반 후보와 RAG 기반 후보 비교
- 현재 입력 적합성, 근거성, 최신성, 비중복성 검사
- 최종 사용자 표시용 추천 결과 확정
- 선택/통합 이유와 근거 메시지 ID 반환

이 모듈은 새로운 기억을 검색하거나 저장하지 않습니다. 전달받은 후보와 근거 안에서만 결정합니다.

## 2. 주요 진입점

```python
from answer_verifier import verify_answer

verified = verify_answer(answers)
```

또는 클래스 직접 사용:

```python
from answer_verifier import AnswerVerifier

verified = AnswerVerifier().invoke(answers)
```

## 3. 입력 형식

입력은 `create_answer.get_answer(payload, context)`의 출력입니다.

```json
{
  "ok": true,
  "agent_id": "answer-creator-dummy",
  "module": "create_answer",
  "candidates": [
    {
      "candidate_id": "candidate-context-dummy",
      "candidate_type": "context_based",
      "recommendations": {
        "context_based": [
          {
            "rank": 1,
            "category": "context_based",
            "text": "최근 대화맥락기반 추천 문구",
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
      "recommendations": {
        "fact_based": [],
        "person_based": []
      },
      "used_memory_ids": ["mem-dummy-1"],
      "evidence_message_ids": ["dummy-message-1"],
      "uncertainty": "dummy_no_real_rag"
    }
  ],
  "retrieved_memories": []
}
```

## 4. 입력 필드 설명

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `candidates` | array | 평가 대상 1차 후보 배열. |
| `candidates[].candidate_id` | string | 후보 고유 ID. |
| `candidates[].candidate_type` | string | 후보 유형. |
| `candidates[].recommendations` | object | 후보가 제안한 카테고리별 추천. |
| `candidates[].used_memory_ids` | array | 후보가 사용한 기억 ID. |
| `candidates[].evidence_message_ids` | array | 후보 근거 메시지 ID. |
| `candidates[].uncertainty` | string | 후보 생성 모듈이 밝힌 제한사항. |
| `retrieved_memories` | array | 평가 시 근거 확인에 사용할 수 있는 검색 기억 원본. |

## 5. 출력 형식

```json
{
  "ok": true,
  "agent_id": "answer-verifier-dummy",
  "module": "answer_verifier",
  "decision": {
    "strategy": "merge_context_and_rag_dummy",
    "selected_candidate_ids": [
      "candidate-context-dummy",
      "candidate-rag-dummy"
    ],
    "reason": "더미 단계에서는 context 기반 후보와 RAG 기반 후보를 카테고리별로 병합합니다.",
    "checks": {
      "context_fit": "not_evaluated_dummy",
      "groundedness": "not_evaluated_dummy",
      "recency": "not_evaluated_dummy",
      "non_duplication": "rank_only_dummy"
    }
  },
  "recommendations": {
    "fact_based": [],
    "person_based": [],
    "context_based": []
  },
  "displayable": true,
  "evidence_message_ids": ["dummy-message-1"],
  "verified_at": "2026-07-13T00:00:00+00:00"
}
```

## 6. 출력 필드 설명

| 필드 | 타입 | 설명 |
| --- | --- | --- |
| `ok` | boolean | 평가 성공 여부. |
| `agent_id` | string | 평가 모듈 구현체 ID. |
| `module` | string | 모듈명. 현재 `answer_verifier`. |
| `decision.strategy` | string | 평가/통합 전략 이름. |
| `decision.selected_candidate_ids` | array | 최종 결과에 사용된 후보 ID 목록. |
| `decision.reason` | string | 선택 또는 통합 이유. |
| `decision.checks.context_fit` | string | 현재 맥락 적합성 검사 결과. |
| `decision.checks.groundedness` | string | 근거성 검사 결과. |
| `decision.checks.recency` | string | 최신성 검사 결과. |
| `decision.checks.non_duplication` | string | 중복성 검사 결과. |
| `recommendations.fact_based` | array | 최종 사실 기반 추천 목록. |
| `recommendations.person_based` | array | 최종 인물/관계 기반 추천 목록. |
| `recommendations.context_based` | array | 최종 최근 대화 맥락 기반 추천 목록. |
| `displayable` | boolean | 웹 UI에 표시 가능한지 여부. |
| `evidence_message_ids` | array | 최종 결과가 참조한 원문 메시지 ID 목록. |
| `verified_at` | string | 평가 완료 시각. |

## 7. 최종 웹 응답과의 관계

`UnderTone.recommend_from_draft()`는 이 모듈의 출력을 받아 기존 웹 API 형식으로 감쌉니다.

최종 웹 응답 핵심:

```json
{
  "ok": true,
  "use_case": "conversation_recommendation",
  "k": 2,
  "recommendations": {
    "fact_based": [],
    "person_based": [],
    "context_based": []
  },
  "agent_trace": {
    "filesys_manager": {},
    "create_answer": {},
    "answer_verifier": {}
  }
}
```

따라서 담당자는 `verify_answer(answers)`가 최소한 아래 3개 추천 배열을 반환하게 만들면 웹 UI는 계속 작동합니다.

- `recommendations.fact_based`
- `recommendations.person_based`
- `recommendations.context_based`
