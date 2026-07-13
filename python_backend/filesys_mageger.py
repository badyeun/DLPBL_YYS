"""Dummy memory/filesystem manager agent contract.

팀원 담당 범위:
- 이 파일은 나중에 LangGraph 기반 "기억관리 에이전트"로 교체될 수 있다.
- 현재 구현은 실제 RAG/파일 검색 없이 input-output 규칙을 보여주는 더미다.
- 파일명 `filesys_mageger.py`는 현재 agent.md 요구사항의 철자를 그대로 따른다.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


class FileSysManager:
    """기억관리 에이전트 더미.

    책임:
    1. 웹/채팅 세션 payload에서 현재 입력과 메타데이터를 읽는다.
    2. 최근 대화 맥락과 검색된 기억의 표준 dictionary 형태를 만든다.
    3. 답변 생성 에이전트가 사용할 수 있는 `memory_context`를 반환한다.
    """

    agent_id = "filesys-manager-dummy"

    def invoke(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Return dummy context for answer generation.

        Input state shape:
            {
              "draft": str,
              "k": int,
              "metadata": {...},
              "recent_messages": [message objects]  # optional
            }

        Output shape:
            {
              "ok": True,
              "agent_id": "filesys-manager-dummy",
              "current_input": {...},
              "short_term_context": {...},
              "retrieved_memories": [...],
              "memory_updates": [...]
            }
        """

        metadata = state.get("metadata", {}) or {}
        draft = (state.get("draft") or "").strip()
        k = _safe_k(state.get("k", 2))

        return {
            "ok": True,
            "agent_id": self.agent_id,
            "module": "filesys_mageger",
            "current_input": {
                "draft": draft,
                "draft_length": len(draft),
                "session_id": metadata.get("session_id", "default-1to1"),
                "conversation_date": metadata.get("conversation_date"),
                "anchor_message_index": metadata.get("anchor_message_index"),
            },
            "short_term_context": {
                "summary": "최근 대화 맥락 더미 요약입니다.",
                "recent_messages": state.get("recent_messages", []),
                "source": "dummy_recent_context",
            },
            "retrieved_memories": _dummy_memories(k, draft, metadata),
            "memory_updates": [
                {
                    "action": "noop",
                    "reason": "현재 단계는 팀원 계약 정의용 더미라 실제 기억 파일을 수정하지 않습니다.",
                }
            ],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }


def get_context(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience function used by UnderTone.

    팀원은 이 함수의 반환 dictionary 형태만 지키면 내부 구현을 자유롭게 바꿀 수 있다.
    """

    return FileSysManager().invoke(payload)


def _safe_k(value: Any) -> int:
    try:
        return max(1, min(int(value), 10))
    except (TypeError, ValueError):
        return 2


def _dummy_memories(k: int, draft: str, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
    preview = draft[:24] if draft else "현재 입력"
    base_date = metadata.get("conversation_date") or "2026-07-13"
    return [
        {
            "memory_id": f"mem-dummy-{idx}",
            "category": category,
            "content": f"'{preview}'와 관련된 {label} 더미 기억 {idx}",
            "status": "active",
            "confidence": "dummy",
            "importance": 0.5,
            "evidence_message_ids": [f"dummy-message-{idx}"],
            "mentioned_at": base_date,
            "source": "filesys_mageger_dummy",
        }
        for idx, (category, label) in enumerate(
            [
                ("fact", "사실·사건"),
                ("person_relation", "관계·인물"),
                ("conversation_state", "대화 상황"),
            ][: max(1, min(k, 3))],
            start=1,
        )
    ]
