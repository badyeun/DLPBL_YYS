from __future__ import annotations

import hashlib
import math
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python_backend"))

from memory_rag.simple_rag import SimpleMemoryRAG  # noqa: E402


class DeterministicEmbeddings:
    """Small local embedding used to test Chroma without external API calls."""

    def embed_documents(self, texts):
        return [self._embed(text) for text in texts]

    def embed_query(self, text):
        return self._embed(text)

    @staticmethod
    def _embed(text):
        digest = hashlib.sha256(text.encode("utf-8")).digest()[:8]
        vector = [float(value) for value in digest]
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class SimpleMemoryRAGStorageTest(unittest.TestCase):
    def test_upsert_updates_changed_content_and_preserves_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rag = SimpleMemoryRAG(
                embeddings=DeterministicEmbeddings(),
                persist_directory=tmp,
                collection_name="test_upsert",
                seed_memories=[],
            )
            original = {
                "memory_id": "mem-001",
                "session_id": "s",
                "category": "person_based",
                "content": "풋살에 관심이 있어.",
                "evidence_message_ids": ["friend-msg-001"],
                "status": "active",
            }
            created = rag.upsert_memories([original])
            unchanged = rag.upsert_memories([original])
            changed = dict(original)
            changed["content"] = "요즘 풋살하는 재미에 푹 빠져 있어."
            changed["evidence_message_ids"] = [
                "friend-msg-001",
                "friend-msg-002",
            ]
            updated = rag.upsert_memories([changed])

            self.assertEqual(created["created"], 1)
            self.assertEqual(unchanged["unchanged"], 1)
            self.assertEqual(updated["updated"], 1)
            stored = rag.list_memories("s")
            self.assertEqual(stored[0]["content"], changed["content"])
            self.assertEqual(
                stored[0]["evidence_message_ids"],
                changed["evidence_message_ids"],
            )

    def test_resolved_context_is_marked_inactive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rag = SimpleMemoryRAG(
                embeddings=DeterministicEmbeddings(),
                persist_directory=tmp,
                collection_name="test_resolve",
                seed_memories=[],
            )
            rag.upsert_memories(
                [
                    {
                        "memory_id": "mem-context",
                        "session_id": "s",
                        "category": "context_based",
                        "content": "주말 일정의 답을 기다리고 있어.",
                        "evidence_message_ids": ["friend-msg-001"],
                        "status": "active",
                        "expires_on": "2026-07-20",
                    }
                ]
            )
            self.assertEqual(rag.resolve_context_memories(["mem-context"]), 1)
            stored = rag.list_memories("s")
            self.assertEqual(stored[0]["status"], "resolved")

    def test_july_14_query_can_retrieve_july_13_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rag = SimpleMemoryRAG(
                embeddings=DeterministicEmbeddings(),
                persist_directory=tmp,
                collection_name="test_cross_day",
                seed_memories=[],
            )
            rag.upsert_memories(
                [
                    {
                        "memory_id": "mem-day13",
                        "session_id": "s",
                        "category": "fact_based",
                        "content": "히사이시조 콘서트는 10월 28일에 열려.",
                        "evidence_message_ids": ["friend-msg-20260713-0001"],
                        "status": "active",
                    }
                ]
            )
            result = rag.retrieve(
                query="히사이시조 콘서트는 10월 28일에 열려.",
                k=2,
                session_id="s",
                conversation_date="2026-07-14",
            )
            self.assertEqual(
                result["retrieved_memories"][0]["memory_id"],
                "mem-day13",
            )


if __name__ == "__main__":
    unittest.main()
