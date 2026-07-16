from __future__ import annotations

import json
from typing import Any, Dict

try:
    from .memory_processor import MemoryProcessor
    from .settings import CONTEXT_MAX_MESSAGES, RAG_DEFAULT_K, RAG_MAX_K
    from .simple_rag import SimpleMemoryRAG
except ImportError:
    from memory_processor import MemoryProcessor
    from settings import CONTEXT_MAX_MESSAGES, RAG_DEFAULT_K, RAG_MAX_K
    from simple_rag import SimpleMemoryRAG


class FileSysManager:
    """payload를 받아 카테고리 3종으로 구성된 기억 묶음 Top-k를 반환한다."""

    agent_id = "filesys-manager-basic-rag"

    def __init__(
        self,
        processor: MemoryProcessor | None = None,
        rag: SimpleMemoryRAG | None = None,
    ):
        self.rag = rag or SimpleMemoryRAG()
        self._processor = processor

    def invoke(self, state: Dict[str, Any]) -> Dict[str, Any]:

        metadata = state.get("metadata", {}) or {}
        draft = (state.get("draft") or "").strip()
        k = _safe_k(state.get("k", RAG_DEFAULT_K))

        session_id = metadata.get(
            "session_id",
            "default-1to1",
        )

        rag_result = self.rag.retrieve(
            query=draft,
            k=k,
            session_id=session_id,
            conversation_date=metadata.get("conversation_date"),
        )
        rag_result["conversation_context"] = _conversation_context(state)
        return rag_result

    def update(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Process completed messages once and persist the resulting memories."""

        metadata = payload.get("metadata", {}) or {}
        session_id = str(metadata.get("session_id") or "default-1to1")
        processor = self._processor
        if processor is None:
            processor = MemoryProcessor()
            self._processor = processor

        processed = processor.process(
            payload,
            existing_memories=self.rag.list_memories(session_id),
        )
        storage_result = self.rag.upsert_memories(processed["memories"])
        resolved_count = self.rag.resolve_context_memories(
            processed["resolved_context_memory_ids"]
        )
        return {
            "ok": True,
            "message": "RAG파일시스템업데이트완료",
            "stored": storage_result,
            "resolved": resolved_count,
            "rejected": len(processed.get("rejections", [])),
            "rejections": processed.get("rejections", []),
        }


def get_context(payload: Dict[str, Any]) -> Dict[str, Any]:
    """MD 1번 계약의 memory_context를 반환한다."""

    global _MANAGER
    if _MANAGER is None:
        _MANAGER = FileSysManager()
    return _MANAGER.invoke(payload)


def update_memories(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Store completed chat messages without running draft retrieval."""

    global _MANAGER
    if _MANAGER is None:
        _MANAGER = FileSysManager()
    return _MANAGER.update(payload)


_MANAGER: FileSysManager | None = None


def _safe_k(value: Any) -> int:
    try:
        return max(1, min(int(value), RAG_MAX_K))
    except (TypeError, ValueError):
        return RAG_DEFAULT_K


def _conversation_context(state: Dict[str, Any]) -> str:
    """Render recent conversation as `speaker_id : "text"` lines for the prompt."""

    return _format_conversation_context(_conversation_context_messages(state))


def _format_conversation_context(messages: list[Dict[str, Any]]) -> str:
    # TODO: content.image가 있는 메시지의 표시 방식은 아직 정해지지 않았다.
    # 지금은 이미지가 있는 메시지 자체가 없어서 text만 사용한다.
    return "\n".join(
        f'{message["id"]} : '
        f'{json.dumps(message["content"].get("text") or "", ensure_ascii=False)}'
        for message in messages
    )


def _conversation_context_messages(state: Dict[str, Any]) -> list[Dict[str, Any]]:
    """Return only the stable id/content fields required by the answer creator.

    검색 흐름의 입력 계약은 payload의 recent_messages다. 답변 생성기가 원본
    payload(recent_messages)와 memory_context(conversation_context 문자열)를 함께
    받으므로, 여기서 문자열 필드명을 conversation_context로 유지해도 이름이 겹치지
    않는다. 이미 문자열/구조화된 conversation_context가 들어오면 그대로 사용한다.
    """

    supplied = state.get("conversation_context")
    if supplied is not None:
        if not isinstance(supplied, list):
            raise ValueError("conversation_context는 배열이어야 합니다.")
        context = []
        for message in supplied:
            if not isinstance(message, dict):
                raise ValueError("conversation_context 항목은 객체여야 합니다.")
            speaker_id = str(message.get("id") or "").strip()
            content = message.get("content")
            if not speaker_id or not isinstance(content, dict):
                raise ValueError("conversation_context에는 id와 content가 필요합니다.")
            context.append({"id": speaker_id, "content": dict(content)})
        return context[-CONTEXT_MAX_MESSAGES:]

    context = []
    for message in state.get("recent_messages", []) or []:
        message_id = str(message.get("message_id") or "")
        speaker_id = message_id.split("-msg-", 1)[0] if "-msg-" in message_id else message_id
        context.append(
            {
                "id": speaker_id,
                "content": {
                    "text": str(message.get("text") or ""),
                    "image": None,
                },
            }
        )
    return context[-CONTEXT_MAX_MESSAGES:]
