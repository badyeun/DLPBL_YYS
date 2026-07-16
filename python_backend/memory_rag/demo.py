"""End-to-end memory-only demo over the fixed JSONL fixtures."""

from __future__ import annotations

import json
import tempfile
from collections import Counter
from pathlib import Path
from time import perf_counter
from typing import Any, Dict

from .filesys_manager import FileSysManager
from .jsonl_adapter import discover_topic_directories, load_topic_payload
from .simple_rag import PROJECT_ROOT, SimpleMemoryRAG


def run_memory_demo(data_directory: str | Path | None = None) -> Dict[str, Any]:
    """Process every test conversation and retrieve all three memory categories."""

    data_root = Path(data_directory or PROJECT_ROOT / "data")
    topic_directories = discover_topic_directories(data_root)
    if not topic_directories:
        raise ValueError(f"테스트 대화 디렉터리가 없습니다: {data_root}")

    started = perf_counter()
    results = []
    total_messages = 0
    total_stored = Counter()
    total_retrieved = Counter()
    total_cross_day_retrieved = Counter()
    total_rejections = Counter()

    # A temporary Chroma directory makes every demo repeatable and keeps the
    # project's normal memory collection untouched.
    with tempfile.TemporaryDirectory(prefix="undertone-memory-demo-") as tmp:
        rag = SimpleMemoryRAG(
            persist_directory=tmp,
            collection_name="undertone_memory_demo",
            seed_memories=[],
        )
        manager = FileSysManager(rag=rag)

        for directory in topic_directories:
            day13_payload = load_topic_payload(
                directory,
                k=2,
                include_dates=["2026-07-13"],
            )
            day14_payload = load_topic_payload(
                directory,
                k=2,
                include_dates=["2026-07-14"],
            )
            full_payload = load_topic_payload(directory, k=2)
            total_messages += len(full_payload["recent_messages"])

            day13_update = manager.update(day13_payload)
            # Before storing July 14, use its latest message to search only the
            # memories accumulated on July 13. This proves cross-day retrieval.
            cross_day_context = manager.invoke(full_payload)
            cross_day_memories = [
                memory
                for memory in cross_day_context["retrieved_memories"]
                if any(
                    "20260713" in evidence_id
                    for evidence_id in memory.get("evidence_message_ids", [])
                )
            ]
            cross_day_counts = Counter(
                memory["category"] for memory in cross_day_memories
            )
            total_cross_day_retrieved.update(cross_day_counts)

            day14_update = manager.update(day14_payload)
            total_rejections.update(
                item["reason"]
                for result in (day13_update, day14_update)
                for item in result.get("rejections", [])
            )
            session_memories = rag.list_memories(
                full_payload["metadata"]["session_id"]
            )
            stored_counts = Counter(
                memory["category"]
                for memory in session_memories
                if memory.get("status", "active") == "active"
            )
            total_stored.update(stored_counts)

            search_payload = dict(full_payload)
            search_payload["recent_messages"] = []
            context = manager.invoke(search_payload)
            retrieved_counts = Counter(
                memory["category"]
                for memory in context["retrieved_memories"]
            )
            total_retrieved.update(retrieved_counts)

            results.append(
                {
                    "topic": directory.name,
                    "message_count": len(full_payload["recent_messages"]),
                    "local_user_id": full_payload["metadata"]["id"],
                    "session_id": full_payload["metadata"]["session_id"],
                    "day13_update": day13_update,
                    "day14_update": day14_update,
                    "stored_by_category": dict(stored_counts),
                    "draft": full_payload["draft"],
                    "conversation_context_count": len(
                        context["conversation_context"].splitlines()
                    ),
                    "cross_day_retrieved_by_category": dict(cross_day_counts),
                    "cross_day_retrieved_memories": cross_day_memories,
                    "retrieved_by_category": dict(retrieved_counts),
                    "retrieved_memories": context["retrieved_memories"],
                }
            )

    llm_calls = len(topic_directories) * 2
    naive_calls = total_messages
    return {
        "ok": True,
        "summary": {
            "conversation_count": len(topic_directories),
            "message_count": total_messages,
            "llm_calls": llm_calls,
            "naive_per_message_calls": naive_calls,
            "llm_call_reduction_percent": round(
                (1 - llm_calls / naive_calls) * 100,
                1,
            ),
            "stored_by_category": dict(total_stored),
            "retrieved_by_category": dict(total_retrieved),
            "cross_day_retrieved_by_category": dict(total_cross_day_retrieved),
            "rejections_by_reason": dict(total_rejections),
            "elapsed_seconds": round(perf_counter() - started, 3),
        },
        "topics": results,
    }


def print_memory_demo(data_directory: str | Path | None = None) -> None:
    print(json.dumps(run_memory_demo(data_directory), ensure_ascii=False, indent=2))


def run_persistent_topic_test(
    topic: str | Path,
    draft: str,
    k: int = 2,
) -> Dict[str, Any]:
    """Store one completed topic in the persistent Chroma and search a draft."""

    topic_directory = Path(topic)
    if not topic_directory.is_absolute():
        topic_directory = PROJECT_ROOT / "data" / topic_directory

    rag = SimpleMemoryRAG()
    manager = FileSysManager(rag=rag)

    # Only completed JSONL messages are extracted and stored.
    completed_payload = load_topic_payload(topic_directory, k=k)
    update_result = manager.update(completed_payload)

    # The unsent draft is used only as the retrieval query and answer context.
    search_payload = load_topic_payload(
        topic_directory,
        draft=draft,
        k=k,
    )
    memory_context = manager.invoke(search_payload)
    stored_memories = rag.list_memories(
        completed_payload["metadata"]["session_id"]
    )

    return {
        "ok": True,
        "topic": topic_directory.name,
        "stored_memory_count": len(stored_memories),
        "update_result": update_result,
        "memory_context": memory_context,
    }


def print_persistent_topic_test(
    topic: str | Path,
    draft: str,
    k: int = 2,
) -> None:
    print(
        json.dumps(
            run_persistent_topic_test(topic, draft, k),
            ensure_ascii=False,
            indent=2,
        )
    )
