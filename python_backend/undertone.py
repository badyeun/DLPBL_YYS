"""Coordinate memory retrieval, grounded generation, and answer ranking."""
from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any, Dict

from answer_generator import get_answer
from answer_verifier import verify_answer
from memory_rag import get_context, update_memories
from memory_rag.settings import RAG_DEFAULT_K, RAG_MAX_K


class UnderTone:
    """Expose the agent pipeline through the local HTTP API."""

    def __init__(self, agent_id: str = "undertone") -> None:
        self.agent_id = agent_id

    def update_rag_filesystem(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        return update_memories(payload)

    def recommend_from_draft(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        request = dict(payload)
        metadata = dict(request.get("metadata") or {})
        try:
            k = max(1, min(int(request.get("k", RAG_DEFAULT_K)), RAG_MAX_K))
        except (TypeError, ValueError):
            k = RAG_DEFAULT_K
        request.update(
            k=k,
            id=str(request.get("id") or metadata.get("id") or "user_a"),
            metadata=metadata,
            recent_messages=request.get("recent_messages") or [],
        )
        context = get_context(request)

        async def generate_and_verify():
            answers = await get_answer(request, context)
            return await verify_answer(answers, t=k)

        verified = asyncio.run(generate_and_verify())
        return {
            "ok": True,
            "agent_id": self.agent_id,
            "k": k,
            "recommendations": verified["recommendations"],
            "metadata": metadata,
        }


if __name__ == "__main__":
    if "--memory-test" in sys.argv:
        from memory_rag.demo import print_memory_demo

        print_memory_demo()
        raise SystemExit(0)

    if "--memory-topic-test" in sys.argv:
        from memory_rag.demo import print_persistent_topic_test

        parser = argparse.ArgumentParser(
            description="완료 대화를 영구 Chroma에 저장하고 전송 전 draft를 검색합니다."
        )
        parser.add_argument("--memory-topic-test", required=True, metavar="TOPIC")
        parser.add_argument("--draft", required=True)
        parser.add_argument("--k", type=int, default=2)
        args = parser.parse_args()
        print_persistent_topic_test(
            topic=args.memory_topic_test,
            draft=args.draft,
            k=args.k,
        )
        raise SystemExit(0)

    sample_payload = {
        "draft": "생일에 그때 뭐 해?",
        "k": 2,
        "metadata": {
            "session_id": "default-1to1",
            "index": 1,
            "conversation_date": "2026-07-13",
            "id": "user-min",
        },
        "recent_messages": [],
    }
    app = UnderTone()
    print(app.recommend_from_draft(sample_payload))
