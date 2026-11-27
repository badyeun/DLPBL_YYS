# 기본 RAG 실행 흐름

실제 사용자 입력이 한 번 들어왔을 때 기억 검색부터 답변 생성기로 전달되기까지의 실행 흐름을 정리한 문서다.

```text
undertone.py
→ filesys_manager.py
→ memory_rag/__init__.py
→ simple_rag.py
→ sample_data.py
→ Chroma
→ simple_rag.py
→ filesys_manager.py
→ create_answer.py
```

## 파일별 역할

| 파일 | 역할 |
| --- | --- |
| `sample_data.py` | 벡터스토어에 저장할 가상 친구 기억 보관 |
| `simple_rag.py` | 임베딩, Chroma 저장, 유사도 검색, JSON 변환 |
| `memory_rag/__init__.py` | `SimpleMemoryRAG`를 외부에서 쉽게 import하도록 연결 |
| `filesys_manager.py` | 웹 payload와 RAG를 연결하는 기억관리 시스템 진입점 |
| `undertone.py` | 전체 처리 흐름을 조정하고 검색 결과를 답변 생성기로 전달 |
| `create_answer.py` | 검색된 기억을 이용해 답변 후보 생성 |
| `__pycache__` | 파이썬이 자동 생성하는 실행 캐시. 직접 수정하지 않음 |

## 전체 실행 순서

### 1. `undertone.py`가 기억 검색 요청

사용자가 작성 중인 문장이 들어오면 `undertone.py`가 다음 코드를 실행한다.

```python
context = get_context(payload)
```

예시 payload는 다음과 같다.

```json
{
  "draft": "너 생일이 언제였지?",
  "k": 2,
  "metadata": {
    "session_id": "default-1to1"
  }
}
```

- `draft`: 사용자가 현재 작성 중인 문장으로, 기억 검색어로 사용한다.
- `k`: 검색할 기억의 최대 개수다.
- `session_id`: 어느 대화방 또는 관계의 기억을 검색할지 구분한다.

이때부터 기억관리 시스템이 시작된다.

---

### 2. `filesys_manager.py`의 `get_context()` 실행

```python
def get_context(payload):
    return FileSysManager().invoke(payload)
```

이 한 줄에서는 다음 두 작업이 순서대로 일어난다.

```text
FileSysManager() 객체 생성
→ 생성된 객체의 invoke(payload) 실행
```

같은 코드를 풀어서 쓰면 다음과 같다.

```python
manager = FileSysManager()
rag_result = manager.invoke(payload)
return rag_result
```

`invoke`는 파이썬의 특별한 예약어가 아니라, 입력을 받아 해당 시스템을 실행하기 위해 개발자가 붙인 일반 메서드 이름이다. 여기서는 payload를 분석하고 RAG 검색을 호출하는 역할을 한다.

---

### 3. `memory_rag/__init__.py`가 클래스 연결

`filesys_manager.py` 위쪽에는 다음 import가 있다.

```python
from .memory_rag import SimpleMemoryRAG
```

이때 파이썬은 `memory_rag/__init__.py`를 열고 다음 코드를 확인한다.

```python
from .simple_rag import SimpleMemoryRAG
```

`__init__.py`가 기억 저장이나 검색을 직접 수행하는 것은 아니다. 다음과 같이 짧게 import할 수 있도록 연결하는 통로다.

```python
from .memory_rag import SimpleMemoryRAG
```

이 연결이 없다면 보통 다음처럼 실제 모듈 이름까지 적어야 한다.

```python
from .memory_rag.simple_rag import SimpleMemoryRAG
```

---

### 4. `FileSysManager.__init__()`에서 RAG 객체 생성

```python
def __init__(self):
    self.rag = SimpleMemoryRAG()
```

`FileSysManager()` 객체가 생성될 때 `__init__()`가 자동 실행된다. 그 안에서 `SimpleMemoryRAG()` 객체를 만들어 `self.rag`에 저장한다.

이때 `simple_rag.py`의 `SimpleMemoryRAG.__init__()`도 실행된다.

---

### 5. 환경변수와 API 키 확인

`SimpleMemoryRAG.__init__()`의 첫 번째 작업이다.

```python
load_dotenv(PROJECT_ROOT / ".env")

if not os.getenv("OPENAI_API_KEY"):
    raise RuntimeError(...)
```

실행 순서는 다음과 같다.

```text
프로젝트의 .env 읽기
→ OPENAI_API_KEY 확인
→ 키가 없으면 실행 중단
```

문장을 벡터로 바꿀 때 OpenAI 임베딩 모델을 사용하기 때문에 API 키가 필요하다.

---

### 6. 임베딩 모델 준비

```python
self.embeddings = OpenAIEmbeddings(
    model="text-embedding-3-small"
)
```

임베딩 모델은 문장의 의미를 비교할 수 있도록 문장을 숫자 벡터로 변환한다.

```text
"내 생일은 4월 29일이야."
→ [0.021, -0.318, 0.147, ...]
```

이 단계에서는 아직 검색하지 않는다. 이후 Chroma가 저장과 검색에 사용할 임베딩 모델을 준비한 상태다.

---

### 7. Chroma 연결

```python
self.vectorstore = Chroma(
    collection_name="undertone_memories",
    embedding_function=self.embeddings,
    persist_directory=str(CHROMA_DIRECTORY),
)
```

Chroma 데이터 저장 위치는 다음과 같다.

```text
data/simple_rag_chroma/
```

이 코드는 저장된 Chroma 데이터가 있으면 다시 연결하고, 없으면 새로 생성한다.

`embedding_function=self.embeddings`로 설정했기 때문에 Chroma에 문장을 추가하거나 검색할 때 OpenAI 임베딩을 사용한다.

---

### 8. `sample_data.py`의 기억 불러오기

`simple_rag.py` 위쪽에서 샘플 데이터를 import한다.

```python
from .sample_data import SAMPLE_MEMORIES
```

기억 데이터는 다음과 같은 형태다.

```python
SAMPLE_MEMORIES = [
    {
        "memory_id": "mem-001",
        "category": "fact_based",
        "content": "내 생일은 4월 29일이야.",
        # ...
    },
]
```

`sample_data.py`는 원본 데이터를 가지고 있을 뿐이다. 임베딩, 저장, 검색은 `simple_rag.py`가 담당한다.

---

### 9. 샘플 기억을 Chroma에 append

`SimpleMemoryRAG.__init__()` 마지막 부분에서 다음 코드가 실행된다.

```python
self.append_memories(SAMPLE_MEMORIES)
```

#### 9-1. 입력 검증

```python
validate_memory(memory)
```

다음 필수 필드가 있는지 검사한다.

```text
memory_id
session_id
category
content
message_id
```

`category`가 다음 세 종류 중 하나인지도 확인한다.

```text
fact_based
person_based
context_based
```

#### 9-2. 기존 저장 ID 확인

```python
existing_data = self.vectorstore.get()
existing_ids = set(existing_data.get("ids", []))
```

이미 Chroma에 들어 있는 `memory_id`를 확인한다.

#### 9-3. 새로운 기억만 선택

```python
new_memories = [
    memory
    for memory in memories
    if memory["memory_id"] not in existing_ids
]
```

예를 들어 `mem-001`이 이미 저장되어 있으면 다시 넣지 않는다. 프로그램을 재실행할 때 같은 기억이 계속 중복 저장되는 것을 방지한다.

#### 9-4. `Document`로 변환

```python
Document(
    page_content=memory["content"],
    metadata={
        "memory_id": memory["memory_id"],
        "session_id": memory["session_id"],
        "category": memory["category"],
        "message_id": memory["message_id"],
    },
)
```

각 필드의 역할은 다음과 같다.

```text
page_content → 임베딩하고 검색할 실제 문장
metadata     → 검색 결과와 함께 돌려받을 부가 정보
```

#### 9-5. Chroma 저장

```python
self.vectorstore.add_documents(
    documents=documents,
    ids=ids,
)
```

이 호출 안에서 다음 작업이 일어난다.

```text
content 임베딩
→ 벡터 생성
→ 벡터 + 원문 + metadata를 Chroma에 저장
```

---

### 10. `filesys_manager.py`가 payload 분석

RAG 객체 준비가 끝나면 `FileSysManager.invoke()` 내부가 실행된다.

```python
metadata = state.get("metadata", {}) or {}
draft = (state.get("draft") or "").strip()
k = _safe_k(state.get("k", 2))
session_id = metadata.get("session_id", "default-1to1")
```

`get_context(payload)`에서 넘긴 `payload`와 `invoke(state)`의 `state`는 이름만 다를 뿐 같은 데이터다.

여기서 다음 값을 꺼낸다.

```text
draft      → 검색어
k          → 검색할 기억 개수
session_id → 검색할 대화방 또는 관계
```

`_safe_k()`는 `k`를 안전한 정수로 바꾸고 최소 1, 최대 10으로 제한한다.

---

### 11. `simple_rag.py`에 검색 요청

```python
rag_result = self.rag.retrieve(
    query=draft,
    k=k,
    session_id=session_id,
)
```

각 값은 다음과 같이 전달된다.

```text
draft      → query
k          → k
session_id → session_id
```

`self.rag`는 앞서 만든 `SimpleMemoryRAG` 객체다. 따라서 이 코드는 `simple_rag.py`에 정의된 `retrieve()` 메서드를 실행한다.

---

### 12. 빈 입력 검사

```python
query = (query or "").strip()

if not query:
    return {
        "retrieved_memories": []
    }
```

사용자가 아무것도 입력하지 않았다면 OpenAI 임베딩이나 Chroma 검색을 실행하지 않고 빈 결과를 반환한다.

---

### 13. Chroma 유사도 Top-k 검색

```python
results = self.vectorstore.similarity_search_with_score(
    query=query,
    k=safe_k(k),
    filter={
        "session_id": session_id
    },
)
```

이 지점에서 실제 RAG 검색이 일어난다.

```text
draft를 OpenAI 임베딩으로 벡터화
→ 같은 session_id의 기억만 검색 대상으로 선택
→ 질문 벡터와 저장된 기억 벡터의 유사도 비교
→ 가장 가까운 상위 k개 반환
```

예를 들면 다음과 같다.

```text
검색어: "너 생일이 언제였지?"

1위: "내 생일은 4월 29일이야."
2위: "생일 당일에는 아직 별 계획 없어."
```

현재 `category`는 검색 필터가 아니다. 세 카테고리의 전체 기억을 대상으로 검색하고, 선택된 기억에 저장되어 있던 `category`가 결과에 포함된다.

---

### 14. Chroma 결과를 JSON으로 변환

Chroma의 검색 결과는 다음과 같은 형태다.

```python
[
    (Document(...), score),
    (Document(...), score),
]
```

이를 시스템의 입출력 계약에 맞는 JSON 형태로 변환한다.

```python
return {
    "retrieved_memories": [
        {
            "memory_id": document.metadata["memory_id"],
            "category": document.metadata["category"],
            "content": document.page_content,
            "evidence_message_ids": [
                document.metadata["message_id"]
            ],
        }
        for document, _score in results
    ]
}
```

필드 변환 관계는 다음과 같다.

```text
Document.page_content → content
metadata.memory_id    → memory_id
metadata.category     → category
metadata.message_id   → evidence_message_ids
```

현재 검색 점수는 `_score`로 받지만 최종 JSON에는 포함하지 않는다.

---

### 15. 검색 결과를 `rag_result`에 저장

`retrieve()`가 반환한 결과는 다시 `filesys_manager.py`의 다음 변수에 저장된다.

```python
rag_result = {
    "retrieved_memories": [
        # 검색된 기억들
    ]
}
```

그다음 다음 코드로 결과를 그대로 반환한다.

```python
return rag_result
```

즉, `rag_result`는 별도의 고정값이 아니라 `SimpleMemoryRAG.retrieve()`가 실제 검색을 수행해 만든 반환값이다.

---

### 16. `get_context()`가 `undertone.py`로 결과 반환

호출 순서를 다시 펼치면 다음과 같다.

```python
context = get_context(payload)
```

```text
get_context(payload)
→ FileSysManager().invoke(payload)
→ self.rag.retrieve(...)
→ rag_result 반환
→ get_context() 반환
→ undertone.py의 context에 저장
```

최종적으로 `context`에는 다음 형태의 값이 들어간다.

```json
{
  "retrieved_memories": [
    {
      "memory_id": "mem-001",
      "category": "fact_based",
      "content": "내 생일은 4월 29일이야.",
      "evidence_message_ids": ["msg-001"]
    }
  ]
}
```

---

### 17. 답변 생성기로 전달

`undertone.py`는 검색된 기억을 답변 생성기에 전달한다.

```python
answers = get_answer(payload, context)
```

`create_answer.py`는 다음과 같이 기억 목록을 꺼낸다.

```python
memories = memory_context.get(
    "retrieved_memories",
    [],
)
```

이후 검색된 기억을 이용해 RAG 기반 답변 후보를 생성한다.

## 가장 간단한 파일 흐름

```text
sample_data.py
  └─ 검색할 원본 기억 보관

simple_rag.py
  ├─ 기억 검증
  ├─ Document 변환
  ├─ 임베딩
  ├─ Chroma 저장
  ├─ Top-k 검색
  └─ retrieved_memories JSON 생성

memory_rag/__init__.py
  └─ SimpleMemoryRAG import 통로

filesys_manager.py
  ├─ payload에서 draft, k, session_id 추출
  ├─ SimpleMemoryRAG.retrieve() 호출
  └─ 검색 결과 반환

undertone.py
  └─ 검색 결과를 create_answer.py에 전달

create_answer.py
  └─ 검색된 기억을 이용해 답변 후보 생성
```

## 핵심 요약

```text
샘플 기억 준비
→ 기억을 숫자 벡터로 변환해 Chroma에 저장
→ 사용자 draft도 숫자 벡터로 변환
→ 의미가 가장 비슷한 기억 k개 검색
→ retrieved_memories JSON 생성
→ 답변 생성기로 전달
```

`__pycache__`는 파이썬이 빠른 재실행을 위해 자동 생성한 바이트코드 캐시다. RAG 동작과 직접적인 관련이 없으며 Git에도 올리지 않는 것이 일반적이다.

현재 구조에서는 `get_context()`를 호출할 때마다 `FileSysManager()`와 `SimpleMemoryRAG()`가 새로 생성된다. 기본 기능 테스트에는 문제가 없지만, 이후에는 서버 시작 시 한 번만 객체를 생성하고 재사용하는 방식으로 고도화할 수 있다.
