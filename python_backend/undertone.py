"""Dummy UnderTone agent system.

The public HTTP API remains stable for the web server, but the internals now
show the intended team split:

1. filesys_manager.get_context      -> memory/filesystem manager agent
2. create_answer.get_answer         -> answer creation agent
3. answer_verifier.verify_answer    -> answer verification agent

All modules are dummy-only.  They define JSON-like dictionary contracts so each
team member can later replace one module independently.
"""

from __future__ import annotations

import argparse
import sys
from typing import Any, Dict

from answer_verifier import verify_answer
from create_answer import get_answer
from filesys_manager import get_context, update_memories


class UnderTone:
    """Coordinator for the minimal dummy backend."""

    def __init__(self, agent_id: str = "undertone-dummy") -> None:
        self.agent_id = agent_id

    def update_rag_filesystem(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """UseCase1: extract and store memories from completed messages."""

        return update_memories(payload)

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

        # Agent data-flow contract from agent.md / architecture doc.
        context = get_context(payload)
        answers = get_answer(payload,context)
        print(answers)                                  # 이거 뜨기만하면된다.
        verified_answer = verify_answer(answers)        # 이시카없음.

        # Keep the existing frontend API response shape stable.
        return "히히성공!"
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
