from __future__ import annotations

import sys
import unittest
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python_backend"))

from memory_rag.jsonl_adapter import (  # noqa: E402
    discover_topic_directories,
    load_topic_payload,
)


class FixedJsonlAdapterTest(unittest.TestCase):
    def test_all_topic_fixtures_match_the_fixed_contract(self) -> None:
        directories = discover_topic_directories(ROOT / "data")
        self.assertEqual(len(directories), 6)

        seen_sessions = set()
        total_messages = 0
        for directory in directories:
            payload = load_topic_payload(directory, draft="테스트", k=2)
            metadata = payload["metadata"]
            messages = payload["recent_messages"]
            conversation_context = payload["conversation_context"]
            total_messages += len(messages)

            self.assertTrue(metadata["id"])
            self.assertTrue(
                metadata["session_id"].endswith(
                    unicodedata.normalize("NFC", directory.name)
                )
            )
            self.assertNotIn(metadata["session_id"], seen_sessions)
            seen_sessions.add(metadata["session_id"])
            self.assertEqual(metadata["index"], len(messages) + 1)
            self.assertEqual(len({item["message_id"] for item in messages}), len(messages))
            self.assertEqual(len(conversation_context), len(messages) + 1)
            self.assertEqual(
                conversation_context[-1],
                {
                    "id": metadata["id"],
                    "content": {"text": "테스트", "image": None},
                },
            )
            self.assertEqual(set(conversation_context[0]), {"id", "content"})
            self.assertIn("text", conversation_context[0]["content"])
            self.assertTrue(
                any(
                    item["message_id"].startswith(f"{metadata['id']}-")
                    for item in messages
                )
            )
            self.assertTrue(
                any(
                    not item["message_id"].startswith(f"{metadata['id']}-")
                    for item in messages
                )
            )

        self.assertEqual(total_messages, 100)

    def test_latest_message_becomes_draft_and_date_filter_keeps_schema(self) -> None:
        directory = discover_topic_directories(ROOT / "data")[0]
        payload = load_topic_payload(
            directory,
            include_dates=["2026-07-13"],
        )
        self.assertEqual(payload["metadata"]["conversation_date"], "2026-07-13")
        self.assertEqual(
            payload["draft"],
            payload["conversation_context"][-1]["content"]["text"],
        )

    def test_unsent_draft_is_context_only_and_not_stored_as_completed_message(self) -> None:
        directory = discover_topic_directories(ROOT / "data")[0]
        payload = load_topic_payload(directory, draft="전송 전 입력")

        self.assertEqual(payload["draft"], "전송 전 입력")
        self.assertEqual(
            payload["conversation_context"][-1]["content"]["text"],
            "전송 전 입력",
        )
        self.assertNotEqual(
            payload["recent_messages"][-1]["text"],
            "전송 전 입력",
        )


if __name__ == "__main__":
    unittest.main()
