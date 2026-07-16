"""Run the isolated 30-message demo expected to retrieve 2+2+2 memories."""

from __future__ import annotations

import json
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any, Dict

from .filesys_manager import FileSysManager
from .jsonl_adapter import load_topic_payload
from .simple_rag import PROJECT_ROOT, SimpleMemoryRAG


DEMO_TOPIC = PROJECT_ROOT / "data" / "demo_football_plan"
DEMO_DRAFT = "아 토요일 8시에 TV조선으로 어디서 같이 축구 볼지랑 페퍼로니 피자 먹을지 정하자"
EXPECTED_COUNTS = {
    "fact_based": 2,
    "person_based": 2,
    "context_based": 2,
}


def run_six_clue_demo(
    topic_directory: str | Path = DEMO_TOPIC,
    draft: str = DEMO_DRAFT,
) -> Dict[str, Any]:
    """Extract from 30 completed messages, then retrieve exactly two per type."""

    topic = Path(topic_directory)
    completed_payload = load_topic_payload(topic, k=2)
    search_payload = load_topic_payload(topic, draft=draft, k=2)

    with tempfile.TemporaryDirectory(prefix="undertone-six-clue-") as tmp:
        rag = SimpleMemoryRAG(
            persist_directory=tmp,
            collection_name="undertone_six_clue_demo",
            seed_memories=[],
        )
        manager = FileSysManager(rag=rag)
        update_result = manager.update(completed_payload)
        memory_context = manager.invoke(search_payload)
        stored_memories = rag.list_memories(
            completed_payload["metadata"]["session_id"]
        )

    stored_counts = Counter(
        memory["category"]
        for memory in stored_memories
        if memory.get("status", "active") == "active"
    )
    retrieved_counts = Counter(
        memory["category"]
        for memory in memory_context["retrieved_memories"]
    )
    actual_counts = {
        category: retrieved_counts.get(category, 0)
        for category in EXPECTED_COUNTS
    }

    return {
        "ok": actual_counts == EXPECTED_COUNTS,
        "message_count": len(completed_payload["recent_messages"]),
        "draft": draft,
        "stored_by_category": {
            category: stored_counts.get(category, 0)
            for category in EXPECTED_COUNTS
        },
        "retrieved_by_category": actual_counts,
        "update_result": update_result,
        "memory_context": memory_context,
    }


def print_six_clue_demo() -> None:
    print(json.dumps(run_six_clue_demo(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    print_six_clue_demo()
