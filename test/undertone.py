"""Dummy UnderTone agent system.

The public HTTP API remains stable for the web server, but the internals now
show the intended team split:

1. filesys_mageger.get_context      -> memory/filesystem manager agent
2. create_answer.get_answer         -> answer creation agent
3. answer_verifier.verify_answer    -> answer verification agent

All modules are dummy-only.  They define JSON-like dictionary contracts so each
team member can later replace one module independently.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from answer_verifier import verify_answer
from create_answer import get_answer
from filesys_mageger import get_context


class UnderTone:
    """Coordinator for the minimal dummy backend."""

    def __init__(self, agent_id: str = "undertone-dummy") -> None:
        self.agent_id = agent_id

    def update_rag_filesystem(self, payload: Dict[str, Any]) -> Dict[str, Any]: ### 지금은 무시
        """UseCase1: acknowledge a chat-session filesystem update."""

        metadata = payload.get("metadata", {}) or {}
        message = payload.get("message", {}) or {}
        return message      # 기능 지금 안해도딤

    def recommend_from_draft(self, payload: Dict[str, Any]) -> Dict[str, Any]:  ## 
        """UseCase2: run dummy agent pipeline and return web-compatible JSON.
        
        
        # 해아할일
        -> 각자 json형식 지금 원하는대로 정의해서, 
        ---
        승민 : 
            - input : payload
            - output : context

        # 지금 구현에서 k개를 한번에 요청하는지? vs 한번에 일단 1개씩 요청하는가
        예은 :
            - input : context
            - output : answers 

        # k개 답변
        유성 : 
            - input : answers
            - output : verified_answer
        
        
        """



        k = _safe_k(payload.get("k", 2))
        draft = (payload.get("draft") or "").strip()
        metadata = payload.get("metadata", {}) or {}

        # Agent data-flow contract from agent.md / architecture doc.
        context = get_context(payload)
        answers = get_answer(payload, context)
        print(answers)                                  # 중간 JSON 확인
        verified_answer = verify_answer(answers)

        return "히히"


def _safe_k(value: Any) -> int:
    try:
        return max(1, min(int(value), 10))
    except (TypeError, ValueError):
        return 2


def _take_k(items: list[Dict[str, Any]], k: int) -> list[Dict[str, Any]]:
    selected = list(items or [])[:k]
    for idx, item in enumerate(selected, start=1):
        item["rank"] = idx
    return selected


sample_payload = {
    "draft": "생일에 그때 뭐 해?",
    "k": 2,
    "metadata": {
        "session_id": "default-1to1",
        "conversation_date": "2026-07-14",
    },
    "recent_messages": [
        {
            "id": "msg-001",
            "content": {
                "text": "내 생일은 4월 29일이야."
            }
        }
    ]
}  # 승민이가 정한 dict데이터
app = UnderTone()
print(app.recommend_from_draft(sample_payload))
