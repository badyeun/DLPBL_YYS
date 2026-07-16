from __future__ import annotations

import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python_backend"))

from memory_rag.filesys_manager import FileSysManager  # noqa: E402
from memory_rag.jsonl_adapter import load_topic_payload  # noqa: E402
from memory_rag.memory_processor import (  # noqa: E402
    MemoryProcessingResult,
    MemoryProcessor,
    ProcessedMemoryCandidate,
)
from memory_rag.simple_rag import SimpleMemoryRAG  # noqa: E402
from memory_rag.six_clue_demo import DEMO_DRAFT, DEMO_TOPIC  # noqa: E402


class ConstantEmbeddings:
    """All demo memories pass similarity so category and k logic stay isolated."""

    def embed_documents(self, texts):
        return [[1.0, 0.0] for _ in texts]

    def embed_query(self, text):
        return [1.0, 0.0]


class FakeStructuredLLM:
    def invoke(self, messages):
        return MemoryProcessingResult(
            fact_message_ids=[
                "0119-msg-20260715-0002",
                "0119-msg-20260715-0004",
            ],
            processed_memories=[
                ProcessedMemoryCandidate(
                    category="person_based",
                    content="친구랑 같이 축구 경기를 보는 게 진짜 좋아.",
                    evidence_message_ids=["0119-msg-20260715-0006"],
                    person_evidence_type="explicit",
                    person_subject="counterpart",
                ),
                ProcessedMemoryCandidate(
                    category="person_based",
                    content="축구 볼 때는 페퍼로니 피자가 제일 좋아.",
                    evidence_message_ids=["0119-msg-20260715-0008"],
                    person_evidence_type="explicit",
                    person_subject="counterpart",
                ),
                ProcessedMemoryCandidate(
                    category="context_based",
                    content="축구 경기를 어디서 볼지 아직 못 정했어.",
                    evidence_message_ids=[
                        "0062-msg-20260715-0009",
                        "0119-msg-20260715-0010",
                    ],
                ),
                ProcessedMemoryCandidate(
                    category="context_based",
                    content="경기 날 저녁 메뉴를 아직 못 정했어.",
                    evidence_message_ids=[
                        "0062-msg-20260715-0013",
                        "0119-msg-20260715-0014",
                    ],
                ),
            ],
        )


class SixClueDemoTest(unittest.TestCase):
    def test_thirty_messages_flow_to_two_memories_per_category(self) -> None:
        completed_payload = load_topic_payload(DEMO_TOPIC, k=2)
        search_payload = load_topic_payload(DEMO_TOPIC, draft=DEMO_DRAFT, k=2)
        self.assertEqual(len(completed_payload["recent_messages"]), 30)
        self.assertEqual(len(search_payload["conversation_context"]), 31)

        with tempfile.TemporaryDirectory() as tmp:
            rag = SimpleMemoryRAG(
                embeddings=ConstantEmbeddings(),
                persist_directory=tmp,
                collection_name="test_six_clues",
                seed_memories=[],
            )
            manager = FileSysManager(
                processor=MemoryProcessor(llm=FakeStructuredLLM()),
                rag=rag,
            )
            manager.update(completed_payload)
            result = manager.invoke(search_payload)

        counts = Counter(
            memory["category"] for memory in result["retrieved_memories"]
        )
        self.assertEqual(
            counts,
            Counter(
                {
                    "fact_based": 2,
                    "person_based": 2,
                    "context_based": 2,
                }
            ),
        )
        self.assertEqual(len(result["retrieved_memories"]), 6)
        self.assertTrue(
            result["conversation_context"].splitlines()[-1].endswith(
                f'"{DEMO_DRAFT}"'
            )
        )


if __name__ == "__main__":
    unittest.main()
