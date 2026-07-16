# 1. 기억관리 시스템

## 입력 JSON: payload

```json
{
  "draft": "생일에 그때 뭐 해?",
  "id": "yoosung0714",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1",
    "index": 1,
    "conversation_date": "2026-07-13",
    "id": "2026-07-13-000003-d88c85c9"
  },
  "recent_messages": [
    {
      "message_id": "0106",
      "text": "내 생일은 4월 29일이야."
    }
  ]
}
```

## 출력 JSON: memory_context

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
      "category": "fact_based",
      "content": "이번 주 토요일에는 부산에 갈 거야.",
      "evidence_message_ids": ["msg-002"]
    },
    {
      "memory_id": "mem-003",
      "category": "person_based",
      "content": "꽃 선물을 받으면 기분이 좋아.",
      "evidence_message_ids": ["msg-003"]
    },
    {
      "memory_id": "mem-004",
      "category": "person_based",
      "content": "요즘 풋살하는 재미에 푹 빠져 있어.",
      "evidence_message_ids": ["msg-004"]
    },
    {
      "memory_id": "mem-005",
      "category": "context_based",
      "content": "생일 당일에는 아직 별 계획이 없어.",
      "evidence_message_ids": ["msg-005"]
    },
    {
      "memory_id": "mem-006",
      "category": "context_based",
      "content": "아까 네가 한 말 때문에 조금 서운했어.",
      "evidence_message_ids": ["msg-006"]
    }
  ],
  "conversation_context": "0106 : \"안녕, 너 이지클래식에서 앙코르 콘서트한다는 거 들었어?\"\n0141 : \"응, 들었어! 이번에도 히사이시조 영화음악 콘서트를 열 거래.\"\n0106 : \"오 정말? 히사이시 조 콘서트인줄은 몰랐네. 넘나 좋은걸? 언제 개최되는 거야?\""
}
```

# 2. 답변 생성기

## 입력 JSON 1: payload

1번 기억관리 시스템에 전달한 원본 `payload`를 그대로 사용한다.

```json
{
  "draft": "생일에 그때 뭐 해?",
  "id": "yoosung0714",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1",
    "index": 1,
    "conversation_date": "2026-07-13",
    "id": "2026-07-13-000003-d88c85c9"
  },
  "recent_messages": [
    {
      "message_id": "0106",
      "text": "내 생일은 4월 29일이야."
    }
  ]
}
```

## 입력 JSON 1 : memory_context

1번 기억관리 시스템의 출력을 그대로 사용한다.

답변 생성기는 `retrieved_memories`에 카테고리별로 최대 `k`개가 들어올 수 있다고 간주한다. 임계값을 통과한 기억이 부족하면 카테고리별 개수는 `k`보다 작거나 `0`일 수 있으며 이는 정상 입력이다. 아래 예시는 `k = 2`이고 세 카테고리가 모두 최대 개수를 채운 경우이므로 총 6개다.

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
      "category": "fact_based",
      "content": "이번 주 토요일에는 부산에 갈 거야.",
      "evidence_message_ids": ["msg-002"]
    },
    {
      "memory_id": "mem-003",
      "category": "person_based",
      "content": "꽃 선물을 받으면 기분이 좋아.",
      "evidence_message_ids": ["msg-003"]
    },
    {
      "memory_id": "mem-004",
      "category": "person_based",
      "content": "요즘 풋살하는 재미에 푹 빠져 있어.",
      "evidence_message_ids": ["msg-004"]
    },
    {
      "memory_id": "mem-005",
      "category": "context_based",
      "content": "생일 당일에는 아직 별 계획이 없어.",
      "evidence_message_ids": ["msg-005"]
    },
    {
      "memory_id": "mem-006",
      "category": "context_based",
      "content": "아까 네가 한 말 때문에 조금 서운했어.",
      "evidence_message_ids": ["msg-006"]
    }
  ],
  "conversation_context": "0106 : \"안녕, 너 이지클래식에서 앙코르 콘서트한다는 거 들었어?\"\n0141 : \"응, 들었어! 이번에도 히사이시조 영화음악 콘서트를 열 거래.\"\n0106 : \"오 정말? 히사이시 조 콘서트인줄은 몰랐네. 넘나 좋은걸? 언제 개최되는 거야?\""
}
```

## 출력 JSON: recommendations = 답변 관리·평가 시스템 입력 JSON

카테고리마다 RAG 없이 전체 `payload`만 사용한 LLM 추천 1개와, 해당 카테고리에서 실제로 전달된 각 검색 기억 하나를 사용한 RAG 추천을 출력한다. 카테고리별 실제 메모리 개수를 `n`이라고 하면 출력 개수는 `n + 1`개이며 `1 <= n + 1 <= k + 1`이다. 부족한 RAG 추천을 빈 객체나 임의의 추천으로 채우지 않는다. `candidates`, `candidate_id`, `candidate_type`, `used_memory_ids` 같은 중간 구조는 출력하지 않는다.

각 카테고리 배열은 LLM-only 추천 1개를 먼저 배치하고, `retrieved_memories`에서 해당 카테고리에 속한 메모리의 입력 순서대로 실제 개수만큼 RAG 추천을 배치한다. 하나의 RAG 메모리에서는 그 메모리의 `category`에 해당하는 추천 하나만 생성한다.

각 추천 항목은 `text`, `rag`, `metadata`를 반드시 포함한다.

- `rag`: 검색 기억을 사용하지 않은 LLM-only 추천은 `false`, 검색 기억을 사용한 RAG 추천은 `true`다. 모델의 판단값이 아니라 답변 생성기가 생성 경로에 따라 지정한다.
- `metadata`: 추후 추천별 평가 정보 등을 확장하기 위한 필드다. 현재는 항상 빈 객체 `{}`를 반환한다.

```json
{
  "draft": "생일에 그때 뭐 해?",
  "id": "yoosung0714",
  "conversation_context": "0106 : \"안녕, 너 이지클래식에서 앙코르 콘서트한다는 거 들었어?\"\n0141 : \"응, 들었어! 이번에도 히사이시조 영화음악 콘서트를 열 거래.\"\n0106 : \"오 정말? 히사이시 조 콘서트인줄은 몰랐네. 넘나 좋은걸? 언제 개최되는 거야?\"",
  "recommendations": {
    "fact_based": [
      {"text": "생일 날짜를 확인해 보세요.", "rag": false, "metadata": {}},
      {"text": "상대방의 생일은 4월 29일이에요.", "rag": true, "metadata": {}},
      {"text": "기억에 따르면 생일은 4월 29일이에요.", "rag": true, "metadata": {}}
    ],
    "person_based": [
      {"text": "생일에 받고 싶은 선물이 있는지 물어보세요.", "rag": false, "metadata": {}},
      {"text": "최근 관심사를 바탕으로 선물을 생각해 보세요.", "rag": true, "metadata": {}},
      {"text": "평소 좋아하던 꽃을 함께 언급해 보세요.", "rag": true, "metadata": {}}
    ],
    "context_based": [
      {"text": "생일 당일에 시간이 되는지 물어보세요.", "rag": false, "metadata": {}},
      {"text": "4월 29일에 시간이 되는지 물어보세요.", "rag": true, "metadata": {}},
      {"text": "생일 당일 계획을 먼저 확인해 보세요.", "rag": true, "metadata": {}}
    ]
  }
}
'''

# 3. 답변 관리·평가 시스템

## 입력 JSON: recommendations

2번 답변 생성기의 출력을 그대로 사용한다. 각 추천 항목의 `rag`와 `metadata`도 평가·정렬 과정에서 보존한다.

```json
{{
    "draft" : "생일에 그때 뭐 해",
    "id" : "yoosung0714"
    "conversation_context" : " "예은":" 아 개배고프다 너 오늘뭐해", "승민" : "저 오늘 풋살하러 점심쯜 갈려구요", "유성": .... ",
    "recommendations": {
        "fact_based": [
        {
            "text": "상대방의 생일은 4월 29일이에요.",
            "rag" : false,
            "metadata" : {}
        },
        {
            "text": "기억에 따르면 생일은 4월 29일이에요.",
            "rag" : true,
            "metadata" : {}
        },
        {
            "text": "생일 날짜를 확인해 보세요.",
            "rag" : true,
            "metadata" : {}
            }
        ],
        "person_based": [
        {
            "text": "생일에 받고 싶은 선물이 있는지 물어보세요.",
            "rag" : false,
            "metadata" : {}
        },
        {
            "text": "평소 좋아하던 꽃을 함께 언급해 보세요.",
            "rag" : true,
            "metadata" : {}
            },
        {
            "text": "최근 관심사를 바탕으로 선물을 생각해 보세요.",
            "rag" : true,
            "metadata" : {}
            }
        ],
        "context_based": [
        {
            "text": "4월 29일에 시간이 되는지 물어보세요.",
            "rag" : false,
            "metadata" : {}
            },
        {
            "text": "생일 당일에 시간이 되는지 물어보세요.",
            "rag" : true,
            "metadata" : {}
            },
        {
            "text": "생일 당일 계획을 먼저 확인해 보세요.",
            "rag" : true,
            "metadata" : {}
        }
        ]
    }
    }
```

## 출력 JSON: recommendations

카테고리별로 실제 전달된 추천을 평가·정렬하고, 전체 추천을 순위대로 출력한다. 각 카테고리에는 최소 1개, 최대 `k + 1`개가 들어온다. 이 단계에서는 `t`를 사용하지 않는다. 추천 순서가 바뀌더라도 각 항목의 `rag`와 `metadata`는 원본 값을 그대로 보존한다.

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

