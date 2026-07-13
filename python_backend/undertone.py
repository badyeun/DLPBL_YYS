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

    def update_rag_filesystem(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """UseCase1: acknowledge a chat-session filesystem update."""

        metadata = payload.get("metadata", {}) or {}
        message = payload.get("message", {}) or {}
        return {
            "ok": True,
            "use_case": "filesystem_management",
            "agent_id": self.agent_id,
            "message": "RAG파일시스템업데이트완료",
            "received": {
                "session_id": metadata.get("session_id") or message.get("session_id"),
                "conversation_date": metadata.get("conversation_date") or message.get("conversation_date"),
                "message_id": message.get("id"),
                "message_index": message.get("index"),
                "day_file": metadata.get("day_file"),
            },
            "module_contract": {
                "owner_module": "filesys_mageger.py",
                "future_function": "FileSysManager.invoke",
                "note": "현재 /memory/update는 웹 호환을 위해 즉시 더미 ack만 반환합니다.",
            },
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }

    def recommend_from_draft(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """UseCase2: run dummy agent pipeline and return web-compatible JSON."""

        k = _safe_k(payload.get("k", 2))
        draft = (payload.get("draft") or "").strip()
        metadata = payload.get("metadata", {}) or {}

        # Agent data-flow contract from agent.md / architecture doc.
        context = get_context(payload)
        answers = get_answer(payload, context)
        verified_answer = verify_answer(answers)

        # Keep the existing frontend API response shape stable.
        return {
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
                "fact_based": _take_k(verified_answer["recommendations"].get("fact_based", []), k),
                "person_based": _take_k(verified_answer["recommendations"].get("person_based", []), k),
                "context_based": _take_k(verified_answer["recommendations"].get("context_based", []), k),
            },
            "agent_trace": {
                "filesys_mageger": {
                    "ok": context.get("ok"),
                    "agent_id": context.get("agent_id"),
                    "output_keys": list(context.keys()),
                    "retrieved_memory_count": len(context.get("retrieved_memories", []) or []),
                },
                "create_answer": {
                    "ok": answers.get("ok"),
                    "agent_id": answers.get("agent_id"),
                    "output_keys": list(answers.keys()),
                    "candidate_count": len(answers.get("candidates", []) or []),
                },
                "answer_verifier": {
                    "ok": verified_answer.get("ok"),
                    "agent_id": verified_answer.get("agent_id"),
                    "output_keys": list(verified_answer.keys()),
                    "decision": verified_answer.get("decision"),
                },
            },
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }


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
