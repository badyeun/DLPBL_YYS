from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings

from .settings import (
    RAG_DEFAULT_K,
    RAG_FETCH_MULTIPLIER,
    RAG_MAX_K,
    RAG_MIN_RELEVANCE_SCORE,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CHROMA_DIRECTORY = PROJECT_ROOT / "data" / "simple_rag_chroma"

ALLOWED_CATEGORIES = {
    "fact_based",
    "person_based",
    "context_based",
}
CATEGORY_ORDER = (
    "fact_based",
    "person_based",
    "context_based",
)

class SimpleMemoryRAG:
    def __init__(
        self,
        embeddings: Any | None = None,
        persist_directory: str | Path | None = None,
        collection_name: str = "undertone_memories",
        seed_memories: Iterable[Dict[str, Any]] | None = None,
    ):
        load_dotenv(PROJECT_ROOT / ".env")

        if embeddings is None and not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError(
                "OPENAI_API_KEY가 없습니다. "
                "프로젝트 루트의 .env 파일을 확인하세요."
            )

        self.embeddings = embeddings or OpenAIEmbeddings(
            model="text-embedding-3-small"
        )

        self.vectorstore = Chroma(
            collection_name=collection_name,
            embedding_function=self.embeddings,
            persist_directory=str(persist_directory or CHROMA_DIRECTORY),
            relevance_score_fn=_l2_distance_to_cosine_relevance,
        )
        # Production memories come only from completed chat messages. Optional
        # seeds remain available for isolated tests without injecting demo data
        # into the normal persistent collection.
        self.upsert_memories(seed_memories or [])

    @property
    def count(self) -> int:
        return self.vectorstore._collection.count()

    def append_memories(
        self,
        memories: Iterable[Dict[str, Any]],
    ) -> int:
        """Backward-compatible insert/update entry point."""

        return self.upsert_memories(memories)["created"]

    def upsert_memories(
        self,
        memories: Iterable[Dict[str, Any]],
    ) -> Dict[str, int]:
        """Insert new memories and update changed memories with fresh embeddings."""

        normalized = [_normalize_memory(memory) for memory in memories]
        if not normalized:
            return {"created": 0, "updated": 0, "unchanged": 0}

        for memory in normalized:
            validate_memory(memory)

        existing_data = self.vectorstore.get(
            ids=[memory["memory_id"] for memory in normalized],
            include=["documents", "metadatas"],
        )
        existing_by_id = {
            memory_id: {
                "content": content,
                "metadata": metadata or {},
            }
            for memory_id, content, metadata in zip(
                existing_data.get("ids", []),
                existing_data.get("documents", []),
                existing_data.get("metadatas", []),
            )
        }

        create_ids = []
        create_documents = []
        update_ids = []
        update_documents = []
        unchanged = 0

        for memory in normalized:
            memory_id = memory["memory_id"]
            document = _memory_to_document(memory)
            previous = existing_by_id.get(memory_id)
            if previous is None:
                create_ids.append(memory_id)
                create_documents.append(document)
                continue

            if (
                previous["content"] == document.page_content
                and _comparable_metadata(previous["metadata"])
                == _comparable_metadata(document.metadata)
            ):
                unchanged += 1
                continue

            update_ids.append(memory_id)
            update_documents.append(document)

        if create_ids:
            self.vectorstore.add_documents(
                documents=create_documents,
                ids=create_ids,
            )
        if update_ids:
            self.vectorstore.update_documents(
                ids=update_ids,
                documents=update_documents,
            )

        return {
            "created": len(create_ids),
            "updated": len(update_ids),
            "unchanged": unchanged,
        }

    def list_memories(self, session_id: str) -> list[Dict[str, Any]]:
        """Return stored memories for preprocessing, without embedding search."""

        data = self.vectorstore.get(
            where={"session_id": {"$eq": session_id}},
            include=["documents", "metadatas"],
        )
        return [
            _stored_memory(memory_id, content, metadata or {})
            for memory_id, content, metadata in zip(
                data.get("ids", []),
                data.get("documents", []),
                data.get("metadatas", []),
            )
        ]

    def resolve_context_memories(self, memory_ids: Iterable[str]) -> int:
        """Mark explicitly resolved context memories as inactive."""

        requested_ids = list(dict.fromkeys(str(item) for item in memory_ids if item))
        if not requested_ids:
            return 0
        data = self.vectorstore.get(
            ids=requested_ids,
            include=["documents", "metadatas"],
        )
        ids = []
        documents = []
        for memory_id, content, metadata in zip(
            data.get("ids", []),
            data.get("documents", []),
            data.get("metadatas", []),
        ):
            metadata = dict(metadata or {})
            if metadata.get("category") != "context_based":
                continue
            metadata["status"] = "resolved"
            ids.append(memory_id)
            documents.append(Document(page_content=content, metadata=metadata))
        if ids:
            self.vectorstore.update_documents(ids=ids, documents=documents)
        return len(ids)

    def retrieve(
        self,
        query: str,
        k: int,
        session_id: str,
        conversation_date: str | None = None,
    ) -> Dict[str, Any]:
        query = (query or "").strip()

        if not query:
            return {
                "retrieved_memories": []
            }

        safe_bundle_count = safe_k(k)
        reference_date = _safe_date(conversation_date)
        memories_by_category: Dict[str, list[Dict[str, Any]]] = {}

        # Embed the draft once and reuse the vector for all three category
        # searches. Chroma's by-vector search returns the raw L2 distance, so we
        # apply the same normalization configured for the query-based path.
        query_vector = self.embeddings.embed_query(query)
        fetch_count = min(
            max(self.count, 1),
            max(
                safe_bundle_count * RAG_FETCH_MULTIPLIER,
                safe_bundle_count,
            ),
        )

        for category in CATEGORY_ORDER:
            raw_results = self.vectorstore.similarity_search_by_vector_with_relevance_scores(
                embedding=query_vector,
                k=fetch_count,
                filter={
                    "$and": [
                        {"session_id": {"$eq": session_id}},
                        {"category": {"$eq": category}},
                    ]
                },
            )
            results = [
                (document, _l2_distance_to_cosine_relevance(distance))
                for document, distance in raw_results
            ]
            category_memories = []

            for document, relevance_score in results:
                if os.getenv("RAG_DEBUG") == "1":
                    print(
                        "[RAG 검색]",
                        f"category={category}",
                        f"score={relevance_score:.4f}",
                        f"memory_id={document.metadata['memory_id']}",
                        f"content={document.page_content}",
                    )

                if relevance_score < RAG_MIN_RELEVANCE_SCORE:
                    continue
                if not _is_active(document.metadata, reference_date):
                    continue

                category_memories.append(
                    {
                        "memory_id": document.metadata["memory_id"],
                        "category": document.metadata["category"],
                        "content": document.page_content,
                        "evidence_message_ids": _metadata_evidence_ids(
                            document.metadata
                        ),
                    }
                )
                if len(category_memories) >= safe_bundle_count:
                    break

            memories_by_category[category] = category_memories

        retrieved_memories = [
            memory
            for category in CATEGORY_ORDER
            for memory in memories_by_category[category][:safe_bundle_count]
        ]
        return {
            "retrieved_memories": retrieved_memories
        }


def validate_memory(memory: Dict[str, Any]) -> None:
    required_fields = {
        "memory_id",
        "session_id",
        "category",
        "content",
        "evidence_message_ids",
    }

    missing_fields = [
        field
        for field in required_fields
        if not memory.get(field)
    ]

    if missing_fields:
        raise ValueError(
            f"기억 필수 필드 누락: {missing_fields}"
        )

    if memory["category"] not in ALLOWED_CATEGORIES:
        raise ValueError(
            f"지원하지 않는 category: {memory['category']}"
        )


def safe_k(value: Any) -> int:
    try:
        return max(1, min(int(value), RAG_MAX_K))
    except (TypeError, ValueError):
        return RAG_DEFAULT_K


def _l2_distance_to_cosine_relevance(distance: float) -> float:
    """Convert squared L2 distance of normalized embeddings to 0~1 relevance."""

    return max(0.0, min(1.0, 1.0 - float(distance) / 2.0))


def _normalize_memory(memory: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(memory)
    evidence_ids = normalized.get("evidence_message_ids")
    if not evidence_ids and normalized.get("message_id"):
        evidence_ids = [normalized["message_id"]]
    normalized["evidence_message_ids"] = list(
        dict.fromkeys(str(item) for item in (evidence_ids or []) if item)
    )
    normalized.setdefault("status", "active")
    return normalized


def _memory_to_document(memory: Dict[str, Any]) -> Document:
    evidence_ids = memory["evidence_message_ids"]
    metadata = {
        "memory_id": memory["memory_id"],
        "session_id": memory["session_id"],
        "category": memory["category"],
        "message_id": evidence_ids[0],
        "evidence_message_ids_json": json.dumps(
            evidence_ids,
            ensure_ascii=False,
        ),
        "status": memory.get("status", "active"),
    }
    if memory.get("expires_on"):
        metadata["expires_on"] = str(memory["expires_on"])
    return Document(page_content=memory["content"], metadata=metadata)


def _comparable_metadata(metadata: Dict[str, Any]) -> Dict[str, Any]:
    keys = {
        "memory_id",
        "session_id",
        "category",
        "message_id",
        "evidence_message_ids_json",
        "status",
        "expires_on",
    }
    return {key: metadata.get(key) for key in keys if metadata.get(key) is not None}


def _metadata_evidence_ids(metadata: Dict[str, Any]) -> list[str]:
    encoded = metadata.get("evidence_message_ids_json")
    if encoded:
        try:
            decoded = json.loads(encoded)
            if isinstance(decoded, list) and decoded:
                return [str(item) for item in decoded]
        except json.JSONDecodeError:
            pass
    message_id = metadata.get("message_id")
    return [str(message_id)] if message_id else []


def _stored_memory(
    memory_id: str,
    content: str,
    metadata: Dict[str, Any],
) -> Dict[str, Any]:
    memory = {
        "memory_id": memory_id,
        "session_id": metadata.get("session_id"),
        "category": metadata.get("category"),
        "content": content,
        "evidence_message_ids": _metadata_evidence_ids(metadata),
        "status": metadata.get("status", "active"),
    }
    if metadata.get("expires_on"):
        memory["expires_on"] = metadata["expires_on"]
    return memory


def _safe_date(value: Any) -> date:
    if not value:
        return date.today()
    try:
        return date.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError(f"날짜는 YYYY-MM-DD 형식이어야 합니다: {value}") from exc


def _is_active(metadata: Dict[str, Any], reference_date: date) -> bool:
    if metadata.get("status", "active") != "active":
        return False
    expires_on = metadata.get("expires_on")
    if not expires_on:
        return True
    return _safe_date(expires_on) >= reference_date
