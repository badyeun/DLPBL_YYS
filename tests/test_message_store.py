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




if __name__ == "__main__":
    unittest.main()
