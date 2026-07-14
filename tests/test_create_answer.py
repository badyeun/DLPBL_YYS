from __future__ import annotations

import sys
import unittest
from pathlib import Path
from typing import Any, Mapping


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python_backend"))

from create_answer import AnswerCreator, get_answer  # noqa: E402


def payload(k: int = 2) -> dict[str, Any]:
    return {
        "draft": "생일에 그때 뭐 해?",
        "k": k,
        "metadata": {
            "session_id": "default-1to1",
            "index": 1,
            "conversation_date": "2026-07-13",
            "id": "2026-07-13-000003-d88c85c9",
        },
        "recent_messages": [
            {"message_id": "msg-001", "text": "내 생일은 4월 29일이야."}
        ],
    }


def memory_context(k: int = 2) -> dict[str, Any]:
    return {
        "retrieved_memories": [
            {
                "memory_id": f"mem-{index:03d}",
                "content": f"검색된 기억 {index}",
                "evidence_message_ids": [f"msg-{index:03d}"],
            }
            for index in range(1, k + 1)
        ]
    }


class RecordingGenerator:
    def __init__(self) -> None:
        self.llm_calls = 0
        self.rag_memory_ids: list[str] = []

    def generate_llm_only(self, request: Mapping[str, Any]) -> dict[str, Any]:
        self.llm_calls += 1
        return self._recommendations("llm")

    def generate_rag_based(
        self,
        request: Mapping[str, Any],
        memory: Mapping[str, Any],
    ) -> dict[str, Any]:
        memory_id = str(memory["memory_id"])
        self.rag_memory_ids.append(memory_id)
        return self._recommendations(memory_id)

    @staticmethod
    def _recommendations(prefix: str) -> dict[str, Any]:
        return {
            "fact_based": [{"text": f"{prefix}-fact"}],
            "person_based": [{"text": f"{prefix}-person"}],
            "context_based": [{"text": f"{prefix}-context"}],
        }


class AnswerCreatorContractTest(unittest.TestCase):
    def test_returns_one_llm_candidate_and_k_rag_candidates(self) -> None:
        result = get_answer(payload(k=2), memory_context(k=2))

        self.assertEqual(list(result), ["candidates"])
        self.assertEqual(len(result["candidates"]), 3)
        self.assertEqual(
            [candidate["candidate_id"] for candidate in result["candidates"]],
            ["llm-001", "rag-001", "rag-002"],
        )
        self.assertEqual(
            [candidate["candidate_type"] for candidate in result["candidates"]],
            ["llm_only", "rag_based", "rag_based"],
        )
        self.assertEqual(result["candidates"][0]["used_memory_ids"], [])
        self.assertEqual(result["candidates"][1]["used_memory_ids"], ["mem-001"])
        self.assertEqual(result["candidates"][2]["used_memory_ids"], ["mem-002"])

    def test_every_candidate_contains_one_item_for_each_category(self) -> None:
        result = get_answer(payload(k=2), memory_context(k=2))

        for candidate in result["candidates"]:
            self.assertEqual(
                set(candidate),
                {"candidate_id", "candidate_type", "recommendations", "used_memory_ids"},
            )
            self.assertEqual(
                set(candidate["recommendations"]),
                {"fact_based", "person_based", "context_based"},
            )
            for items in candidate["recommendations"].values():
                self.assertEqual(len(items), 1)
                self.assertEqual(set(items[0]), {"text"})
                self.assertTrue(items[0]["text"].strip())

    def test_generates_each_rag_candidate_from_exactly_one_memory(self) -> None:
        generator = RecordingGenerator()
        creator = AnswerCreator(generator=generator)

        result = creator.invoke(
            {"request": payload(k=3), "memory_context": memory_context(k=3)}
        )

        self.assertEqual(generator.llm_calls, 1)
        self.assertEqual(generator.rag_memory_ids, ["mem-001", "mem-002", "mem-003"])
        self.assertEqual(len(result["candidates"]), 4)

    def test_rejects_memory_count_that_differs_from_k(self) -> None:
        with self.assertRaisesRegex(ValueError, "exactly payload.k items"):
            get_answer(payload(k=2), memory_context(k=1))

    def test_rejects_duplicate_memory_ids(self) -> None:
        context = memory_context(k=2)
        context["retrieved_memories"][1]["memory_id"] = "mem-001"

        with self.assertRaisesRegex(ValueError, "duplicate memory_id"):
            get_answer(payload(k=2), context)

    def test_rejects_payload_that_does_not_match_the_spec(self) -> None:
        invalid_payload = payload(k=1)
        del invalid_payload["metadata"]["id"]

        with self.assertRaisesRegex(ValueError, "metadata.id"):
            get_answer(invalid_payload, memory_context(k=1))

    def test_rejects_generator_output_with_missing_category(self) -> None:
        class InvalidGenerator(RecordingGenerator):
            def generate_llm_only(self, request: Mapping[str, Any]) -> dict[str, Any]:
                return {"fact_based": [{"text": "fact"}]}

        creator = AnswerCreator(generator=InvalidGenerator())
        with self.assertRaisesRegex(ValueError, "must contain exactly"):
            creator.invoke(
                {"request": payload(k=1), "memory_context": memory_context(k=1)}
            )


if __name__ == "__main__":
    unittest.main()
