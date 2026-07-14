# 1. 기억관리 시스템

## 입력 JSON: payload

```json
{
  "draft": "생일에 그때 뭐 해?",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1",
    "index": 1,
    "conversation_date": "2026-07-13",
    "id": "2026-07-13-000003-d88c85c9"
  },
  "recent_messages": [
    {
      "message_id": "msg-001",
      "text": "내 생일은 4월 29일이야."
    }
  ]
}
```

## 출력 JSON: memory_context

`retrieved_memories`에 `k`개의 context를 담는다.

```json
{
  "retrieved_memories": [
    {
      "memory_id": "mem-001",
      "content": "상대방의 생일은 4월 29일이다.",
      "evidence_message_ids": ["msg-001"]
    },
    {
      "memory_id": "mem-002",
      "content": "상대방은 최근 꽃삽와 운동에 관심이 있다.",
      "evidence_message_ids": ["msg-002"]
    }
  ]
}
```

# 2. 답변 생성기

## 입력 JSON 1: payload

1번 기억관리 시스템에 전달한 원본 `payload`를 그대로 사용한다.

```json
{
  "draft": "생일에 그때 뭐 해?",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1",
    "index": 1,
    "conversation_date": "2026-07-13",
    "id": "2026-07-13-000003-d88c85c9"
  },
  "recent_messages": [
    {
      "message_id": "msg-001",
      "text": "내 생일은 4월 29일이야."
    }
  ]
}
```

## 입력 JSON 2: memory_context

1번 기억관리 시스템의 출력을 그대로 사용한다.

```json
{
  "retrieved_memories": [
    {
      "memory_id": "mem-001",
      "category": "fact_based",
      "content": "내 생일은 4월 29일이야.",
      "evidence_message_ids": ["msg-001"]
    },
    {
      "memory_id": "mem-002",
      "category": "person_based",
      "content": "나는 꽃 선물 받는 걸 좋아해.",
      "evidence_message_ids": ["msg-002"]
    },
    {
      "memory_id": "mem-003",
      "category": "context_based",
      "content": "생일 당일에는 아직 별 계획 없어.",
      "evidence_message_ids": ["msg-003"]
    }
  ]
}
```

## 출력 JSON: candidates

LLM-only 후보 1개와 RAG 후보 `k`개를 합쳐 총 `k + 1`개를 출력한다.

```json
{
  "candidates": [
    {
      "candidate_id": "llm-001",
      "candidate_type": "llm_only",
      "recommendations": {
        "fact_based": [{"text": "생일 날짜를 확인해 보세요."}],
        "person_based": [{"text": "생일에 받고 싶은 선물이 있는지 물어보세요."}],
        "context_based": [{"text": "생일 당일에 시간이 되는지 물어보세요."}]
      },
      "used_memory_ids": []
    },
    {
      "candidate_id": "rag-001",
      "candidate_type": "rag_based",
      "recommendations": {
        "fact_based": [{"text": "상대방의 생일은 4월 29일이에요."}],
        "person_based": [{"text": "최근 관심사를 바탕으로 선물을 생각해 보세요."}],
        "context_based": [{"text": "4월 29일에 시간이 되는지 물어보세요."}]
      },
      "used_memory_ids": ["mem-001"]
    },
    {
      "candidate_id": "rag-002",
      "candidate_type": "rag_based",
      "recommendations": {
        "fact_based": [{"text": "기억에 따르면 생일은 4월 29일이에요."}],
        "person_based": [{"text": "평소 좋아하던 꽃을 함께 언급해 보세요."}],
        "context_based": [{"text": "생일 당일 계획을 먼저 확인해 보세요."}]
      },
      "used_memory_ids": ["mem-002"]
    }
  ]
}
```

# 3. 답변 관리·평가 시스템

## 입력 JSON: candidates

2번 답변 생성기의 출력을 그대로 사용한다.

```json
{
  "candidates": [
    {
      "candidate_id": "llm-001",
      "candidate_type": "llm_only",
      "recommendations": {
        "fact_based": [{"text": "생일 날짜를 확인해 보세요."}],
        "person_based": [{"text": "생일에 받고 싶은 선물이 있는지 물어보세요."}],
        "context_based": [{"text": "생일 당일에 시간이 되는지 물어보세요."}]
      },
      "used_memory_ids": []
    },
    {
      "candidate_id": "rag-001",
      "candidate_type": "rag_based",
      "recommendations": {
        "fact_based": [{"text": "상대방의 생일은 4월 29일이에요."}],
        "person_based": [{"text": "최근 관심사를 바탕으로 선물을 생각해 보세요."}],
        "context_based": [{"text": "4월 29일에 시간이 되는지 물어보세요."}]
      },
      "used_memory_ids": ["mem-001"]
    },
    {
      "candidate_id": "rag-002",
      "candidate_type": "rag_based",
      "recommendations": {
        "fact_based": [{"text": "기억에 따르면 생일은 4월 29일이에요."}],
        "person_based": [{"text": "평소 좋아하던 꽃을 함께 언급해 보세요."}],
        "context_based": [{"text": "생일 당일 계획을 먼저 확인해 보세요."}]
      },
      "used_memory_ids": ["mem-002"]
    }
  ]
}
```

## 출력 JSON: recommendations

`k + 1`개의 후보를 평가·정렬·융합하고, 카테고리별 전체 후보를 순위대로 출력한다. 이 단계에서는 `t`를 사용하지 않는다.

```json
{
  "recommendations": {
    "fact_based": [
      {"text": "상대방의 생일은 4월 29일이에요."},
      {"text": "기억에 따르면 생일은 4월 29일이에요."},
      {"text": "생일 날짜를 확인해 보세요."}
    ],
    "person_based": [
      {"text": "생일에 받고 싶은 선물이 있는지 물어보세요."},
      {"text": "평소 좋아하던 꽃을 함께 언급해 보세요."},
      {"text": "최근 관심사를 바탕으로 선물을 생각해 보세요."}
    ],
    "context_based": [
      {"text": "4월 29일에 시간이 되는지 물어보세요."},
      {"text": "생일 당일에 시간이 되는지 물어보세요."},
      {"text": "생일 당일 계획을 먼저 확인해 보세요."}
    ]
  }
}
```

# 4. UnderTone 최종 API 응답

`t`는 `undertone.py`에서만 관리하는 최종 표출 개수다. 아래 예시는 `t = 2`이다.

```python
t = 2
```

`undertone.py`가 3번의 순위화된 `recommendations`에서 카테고리별 상위 `t`개를 자르고, 원본 `payload`의 `metadata`를 결합한다.

```json
{
  "recommendations": {
    "fact_based": [
      {"text": "상대방의 생일은 4월 29일이에요."},
      {"text": "기억에 따르면 생일은 4월 29일이에요."}
    ],
    "person_based": [
      {"text": "생일에 받고 싶은 선물이 있는지 물어보세요."},
      {"text": "평소 좋아하던 꽃을 함께 언급해 보세요."}
    ],
    "context_based": [
      {"text": "4월 29일에 시간이 되는지 물어보세요."},
      {"text": "생일 당일에 시간이 되는지 물어보세요."}
    ]
  },
  "metadata": {
    "index": 1,
    "conversation_date": "2026-07-13",
    "id": "2026-07-13-000003-d88c85c9"
  }
}
```
