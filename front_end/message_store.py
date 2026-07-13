"""Disk-backed JSONL chat storage for the local web server."""

from __future__ import annotations

import base64
import json
import mimetypes
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


DATA_URL_RE = re.compile(r"^data:(?P<mime>[-\w.+/]+);base64,(?P<data>.+)$", re.DOTALL)


@dataclass(frozen=True)
class PageCursor:
    before_date: Optional[str] = None
    before_index: Optional[int] = None


class MessageStore:
    """Stores one chat session as day-partitioned JSONL files.

    Directory layout:
        data/YYYY/MM/DD/YYYY-MM-DD.jsonl
        data/YYYY/MM/DD/assets/<message-id>.<ext>
    """

    def __init__(self, data_root: Path, session_id: str = "default-1to1") -> None:
        self.data_root = Path(data_root)
        self.session_id = session_id
        self.data_root.mkdir(parents=True, exist_ok=True)

    def append_message(
        self,
        *,
        text: str,
        sender_id: str,
        sender_name: str,
        sender_role: str,
        image: Optional[Dict[str, Any]] = None,
        client_created_at: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> Tuple[Dict[str, Any], Path]:
        now = now or datetime.now().astimezone()
        day = now.date()
        day_dir = self._day_dir(day)
        day_dir.mkdir(parents=True, exist_ok=True)
        day_file = self._day_file(day)

        next_index = self._next_index(day_file)
        message_id = f"{day.isoformat()}-{next_index:06d}-{uuid.uuid4().hex[:8]}"
        image_record = self._save_image(image, day_dir, message_id) if image else None

        record = {
            "schema_version": 1,
            "type": "message",
            "id": message_id,
            "session_id": self.session_id,
            "conversation_date": day.isoformat(),
            "index": next_index,
            "created_at": now.isoformat(),
            "sender": {
                "id": sender_id,
                "display_name": sender_name,
                "role": sender_role,
            },
            "content": {
                "text": text,
                "image": image_record,
            },
            "meta": {
                "source": "front_end_web",
                "client_created_at": client_created_at,
            },
        }

        with day_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record, day_file

    def list_messages(self, *, limit: int = 30, cursor: Optional[PageCursor] = None) -> Dict[str, Any]:
        limit = max(1, min(int(limit or 30), 100))
        cursor = cursor or PageCursor()
        before_date = self._parse_date(cursor.before_date) if cursor.before_date else None
        before_index = cursor.before_index

        collected_newest_first: List[Dict[str, Any]] = []
        for day in self._iter_days_desc(before_date):
            day_file = self._day_file(day)
            records = self._read_day(day_file)
            if before_date and day == before_date and before_index is not None:
                records = [item for item in records if int(item.get("index", 0)) < before_index]
            for item in reversed(records):
                collected_newest_first.append(item)
                if len(collected_newest_first) >= limit + 1:
                    break
            if len(collected_newest_first) >= limit + 1:
                break

        has_more = len(collected_newest_first) > limit
        selected = collected_newest_first[:limit]
        messages = list(reversed(selected))
        next_cursor = None
        if messages:
            oldest = messages[0]
            next_cursor = {
                "before_date": oldest["conversation_date"],
                "before_index": oldest["index"],
            }
        return {
            "ok": True,
            "messages": messages,
            "pagination": {
                "limit": limit,
                "count": len(messages),
                "has_more": has_more,
                "next_cursor": next_cursor,
            },
        }

    def today_metadata(self, day: Optional[date] = None) -> Dict[str, Any]:
        day = day or datetime.now().astimezone().date()
        return {
            "session_id": self.session_id,
            "conversation_date": day.isoformat(),
            "day_file": str(self._day_file(day)),
            "data_layout": "data/YYYY/MM/DD/YYYY-MM-DD.jsonl",
        }

    def _day_dir(self, day: date) -> Path:
        return self.data_root / f"{day:%Y}" / f"{day:%m}" / f"{day:%d}"

    def _day_file(self, day: date) -> Path:
        return self._day_dir(day) / f"{day.isoformat()}.jsonl"

    @staticmethod
    def _parse_date(value: str) -> date:
        return datetime.strptime(value, "%Y-%m-%d").date()

    def _next_index(self, day_file: Path) -> int:
        records = self._read_day(day_file)
        if not records:
            return 1
        return max(int(item.get("index", 0)) for item in records) + 1

    @staticmethod
    def _read_day(day_file: Path) -> List[Dict[str, Any]]:
        if not day_file.exists():
            return []
        records: List[Dict[str, Any]] = []
        with day_file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                records.append(json.loads(line))
        return records

    def _iter_days_desc(self, start_day: Optional[date] = None) -> Iterable[date]:
        available = sorted(self._available_days(), reverse=True)
        if not available:
            return []
        if start_day is None:
            start_day = max(date.today(), available[0])
        return (day for day in available if day <= start_day)

    def _available_days(self) -> List[date]:
        days: List[date] = []
        for path in self.data_root.glob("*/*/*/*.jsonl"):
            try:
                days.append(self._parse_date(path.stem))
            except ValueError:
                continue
        return sorted(set(days))

    def _save_image(self, image: Dict[str, Any], day_dir: Path, message_id: str) -> Optional[Dict[str, Any]]:
        data_url = image.get("data_url") or image.get("dataUrl")
        if not data_url:
            return None
        match = DATA_URL_RE.match(data_url)
        if not match:
            raise ValueError("image.data_url must be a base64 data URL")
        mime_type = match.group("mime")
        raw = base64.b64decode(match.group("data"), validate=True)
        if len(raw) > 5 * 1024 * 1024:
            raise ValueError("image is too large; max 5 MiB")
        ext = mimetypes.guess_extension(mime_type) or ".bin"
        assets_dir = day_dir / "assets"
        assets_dir.mkdir(parents=True, exist_ok=True)
        asset_path = assets_dir / f"{message_id}{ext}"
        asset_path.write_bytes(raw)
        return {
            "id": f"img-{message_id}",
            "mime_type": mime_type,
            "size_bytes": len(raw),
            "original_name": image.get("name"),
            "relative_path": str(asset_path),
            "url": f"/media/{asset_path.relative_to(self.data_root).as_posix()}",
        }
