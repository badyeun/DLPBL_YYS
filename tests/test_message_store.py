from __future__ import annotations

import base64
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "front_end"))
sys.path.insert(0, str(ROOT / "python_backend"))

from message_store import MessageStore, PageCursor  # noqa: E402
from undertone import UnderTone  # noqa: E402


class MessageStoreTest(unittest.TestCase):
    def test_append_message_creates_daily_jsonl_with_incrementing_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = MessageStore(Path(tmp))
            first, first_file = store.append_message(
                text="안녕",
                sender_id="user_a",
                sender_name="나",
                sender_role="local",
                now=datetime(2026, 7, 13, 9, 0, tzinfo=timezone.utc),
            )
            second, second_file = store.append_message(
                text="반가워",
                sender_id="user_b",
                sender_name="상대",
                sender_role="remote",
                now=datetime(2026, 7, 13, 9, 1, tzinfo=timezone.utc),
            )

            self.assertEqual(first_file, second_file)
            self.assertEqual(first_file.name, "2026-07-13.jsonl")
            self.assertEqual(first["index"], 1)
            self.assertEqual(second["index"], 2)
            lines = first_file.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["content"]["text"], "안녕")

    def test_pagination_returns_newest_page_and_older_cursor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = MessageStore(Path(tmp))
            for i in range(5):
                store.append_message(
                    text=f"m{i+1}",
                    sender_id="user_a",
                    sender_name="나",
                    sender_role="local",
                    now=datetime(2026, 7, 13, 9, i, tzinfo=timezone.utc),
                )

            page1 = store.list_messages(limit=2)
            self.assertEqual([m["content"]["text"] for m in page1["messages"]], ["m4", "m5"])
            self.assertTrue(page1["pagination"]["has_more"])

            cursor = page1["pagination"]["next_cursor"]
            page2 = store.list_messages(limit=2, cursor=PageCursor(**cursor))
            self.assertEqual([m["content"]["text"] for m in page2["messages"]], ["m2", "m3"])

    def test_image_data_url_is_saved_as_asset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = MessageStore(Path(tmp))
            data = base64.b64encode(b"fakepng").decode("ascii")
            message, _ = store.append_message(
                text="사진",
                sender_id="user_a",
                sender_name="나",
                sender_role="local",
                image={"name": "a.png", "data_url": f"data:image/png;base64,{data}"},
                now=datetime(2026, 7, 13, 9, 0, tzinfo=timezone.utc),
            )
            image = message["content"]["image"]
            self.assertEqual(image["mime_type"], "image/png")
            self.assertTrue(Path(image["relative_path"]).exists())
            self.assertTrue(image["url"].startswith("/media/"))


class UnderToneTest(unittest.TestCase):
    def test_dummy_recommendations_return_k_items_per_category(self) -> None:
        agent = UnderTone()
        result = agent.recommend_from_draft({"draft": "생일 때", "k": 2, "metadata": {"session_id": "s"}})
        self.assertTrue(result["ok"])
        self.assertEqual(result["k"], 2)
        self.assertEqual(len(result["recommendations"]["fact_based"]), 2)
        self.assertEqual(len(result["recommendations"]["person_based"]), 2)
        self.assertEqual(len(result["recommendations"]["context_based"]), 2)

    def test_dummy_memory_update_acknowledges_rag_update(self) -> None:
        agent = UnderTone()
        result = agent.update_rag_filesystem({"metadata": {"conversation_date": "2026-07-13"}, "message": {"id": "m", "index": 1}})
        self.assertTrue(result["ok"])
        self.assertEqual(result["message"], "RAG파일시스템업데이트완료")


class AgentModuleContractTest(unittest.TestCase):
    def test_dummy_agent_pipeline_exposes_module_contracts(self) -> None:
        from filesys_manager import get_context
        from create_answer import get_answer
        from answer_verifier import verify_answer

        payload = {
            "draft": "민지야 생일때 뭐하고싶다 햇었지?",
            "k": 4,
            "metadata": {"session_id": "s", "conversation_date": "2026-07-13"},
        }
        context = get_context(payload)
        answers = get_answer(payload, context)
        verified = verify_answer(answers)

        self.assertTrue(context["ok"])
        self.assertIn("retrieved_memories", context)
        self.assertTrue(answers["ok"])
        self.assertEqual(len(answers["candidates"]), 2)
        self.assertTrue(verified["ok"])
        self.assertIn("fact_based", verified["recommendations"])
        self.assertIn("person_based", verified["recommendations"])
        self.assertIn("context_based", verified["recommendations"])

    def test_undertone_recommendation_keeps_web_shape_with_agent_trace(self) -> None:
        agent = UnderTone()
        result = agent.recommend_from_draft({
            "draft": "민지야 생일때 뭐하고싶다 햇었지?",
            "k": 4,
            "metadata": {"session_id": "s", "conversation_date": "2026-07-13"},
        })

        self.assertTrue(result["ok"])
        self.assertEqual(result["k"], 4)
        self.assertEqual(len(result["recommendations"]["fact_based"]), 4)
        self.assertEqual(len(result["recommendations"]["person_based"]), 4)
        self.assertEqual(len(result["recommendations"]["context_based"]), 4)
        self.assertIn("agent_trace", result)
        self.assertEqual(result["agent_trace"]["create_answer"]["candidate_count"], 2)


if __name__ == "__main__":
    unittest.main()
