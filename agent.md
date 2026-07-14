# 해야할일
지금 팀원과의 협업을 위해서 이번엔 파이썬 내부에서 AGENT별 json데이터를 분리해야해.

## 흐름도
```mermaid
flowchart TD
    U["사용자"] <--> C["채팅 세션"]

    C -->|"전체 대화 및 신규 메시지"| M["기억관리 에이전트"]
    C -->|"현재 입력 및 단기 맥락"| G["답변 생성 에이전트"]
    M -->|"검색된 관계 기억과 근거"| G

    G -->|"1차 후보 A: Context 기반"| E["답변 평가 에이전트"]
    G -->|"1차 후보 B: RAG 기반"| E
    E -->|"검증·통합된 2차 결과"| C

    C <--> B["일반 백엔드"]
```

> 화살표는 제어 관계가 아니라 **데이터의 흐름**을 의미한다.


## 목표함수
```python
def recommend_from_draft(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """UseCase2: return k dummy recommendations per category."""
        

        try:
            k = int(payload.get("k", 2))
        except (TypeError, ValueError):
            k = 2
        k = max(1, min(k, 10))

        draft = (payload.get("draft") or "").strip()
        metadata = payload.get("metadata", {}) or {}
        ####################################################################################
        ## TODO ##
        

        context = get_context(payload)
        answers = get_answer(payload, context)
        verified_answer = verify_answer(answers)

        verified_answer = {
            "ok": True,
            "use_case": "conversation_recommendation",
            "agent_id": self.agent_id,
            "k": k,
            "metadata": {
                "session_id": metadata.get("session_id", "default-1to1"),
                "conversation_date": metadata.get("conversation_date"),
                "anchor_message_index": metadata.get("anchor_message_index"),
                "draft_length": len(draft),
            },
            "recommendations": {
                "fact_based": self._dummy_items("fact_based", "사실기반 추천", k, draft),
                "person_based": self._dummy_items("person_based", "인물정보기반 추천", k, draft),
                "context_based": self._dummy_items("context_based", "최근 대화맥락기반 추천", k, draft),
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }


        ########################################################################################
        return verified_answer
    
```


# 해야할일
Agent간 상호로 주고받을 dictionary객체 형태 정의.
각각 input-output예시 형태 및 예시 더미값이 채워져있는 더미 함수 구현
- 팀원들은 각각 `create_answer.py`, `filesys_manager.py`, `answer_verifier.py`를 이제 서로 독립적으로 각각 LangGraph 프로젝트를 구현해야한다.

그들의 작업을 시작하기전에 아키텍쳐로서 기본 input-output rule및 전체시스템 아키텍쳐를 이해할수잇게 각각 "독립모듈식 업무"방식을 위해서 위처럼 작동한다.

네가 할일은 그냥 지금 더미함수로 현재 웹서버가 지금과 똑같이 작동되게 더미함수 완성하고, 각각 모듈의 주요함수에 input-output형태를 정의해주는것이다.

각각의 input-output형태는 따로 마크다운 보고서로 각 모듈에 대응되게 하나씩 보고서를 작성하고 각 필드에 대해서도 상세한 설명이 필요하다. 즉, 개발자가 해당 문서만보고 "내가 이런 입력이 들어오면, 어떻게든 이런형태의 질좋은 output을 반환하기만 하면 이시스템은 작동하구나?"를 이해하고 이에 해당 모듈만 독립적으로 작업할 수 있게 해야한다.

-> `create_answer.py`, `filesys_manager.py`, `answer_verifier.py` 및 파이썬 백앤드를 추가구현해서 더미함수 및 모듈을 구현하고 보고서를 작성하라.
