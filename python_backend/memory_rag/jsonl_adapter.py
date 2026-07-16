"""Adapter for the project's fixed chat JSONL fixture format."""

from __future__ import annotations

import json
import unicodedata
from pathlib import Path
from typing import Any, Dict, Iterable, List

from .settings import RAG_DEFAULT_K


REQUIRED_MESSAGE_FIELDS = {
    "schema_version",
    "type",
    "id",
    "session_id",
    "conversation_date",
    "index",
    "created_at",
    "content",
}


def load_topic_payload(
    topic_directory: str | Path,
    draft: str | None = None,
    k: int = RAG_DEFAULT_K,
    include_dates: Iterable[str] | None = None,
) -> Dict[str, Any]:
    """Load all dated JSONL files in one topic as a fixed-contract payload.

    The source `id` is a speaker ID, not a unique message ID. The adapter keeps
    the source files unchanged and derives a stable message ID from speaker,
    date, and per-day index.
    """

    directory = Path(topic_directory)
    paths = sorted(directory.glob("*.jsonl"))
    if not paths:
        raise ValueError(f"JSONL 파일이 없습니다: {directory}")

    messages = []
    raw_session_ids = set()
    allowed_dates = set(include_dates or [])
    for path in paths:
        for line_number, record in _read_jsonl(path):
            _validate_record(record, path, line_number)
            if allowed_dates and str(record["conversation_date"]) not in allowed_dates:
                continue
            raw_session_ids.add(str(record["session_id"]))
            messages.append(record)

    if not messages:
        raise ValueError(f"선택한 날짜에 메시지가 없습니다: {sorted(allowed_dates)}")

    if len(raw_session_ids) != 1:
        raise ValueError(
            f"한 대화 묶음에는 session_id가 하나여야 합니다: {sorted(raw_session_ids)}"
        )

    messages.sort(
        key=lambda item: (
            str(item["conversation_date"]),
            int(item["index"]),
        )
    )
    _validate_daily_indexes(messages)

    local_user_id = str(messages[0]["id"])
    conversation_date = str(messages[-1]["conversation_date"])
    raw_session_id = next(iter(raw_session_ids))
    # All supplied fixtures currently use default-1to1. The topic suffix keeps
    # unrelated test conversations isolated without changing the source JSONL.
    topic_name = unicodedata.normalize("NFC", directory.name)
    session_id = f"{raw_session_id}:{topic_name}"

    recent_messages = [
        {
            "message_id": _message_id(record),
            "text": str(record["content"]["text"]).strip(),
        }
        for record in messages
    ]
    conversation_context = [
        {
            "id": str(record["id"]),
            "content": dict(record["content"]),
        }
        for record in messages
    ]
    if draft is not None:
        current_draft = str(draft).strip()
        if not current_draft:
            raise ValueError("draft는 비어 있을 수 없습니다.")
        # The draft is not a completed message and must never enter
        # recent_messages/storage. It is appended only to the answer creator's
        # conversation context so the current unsent input remains visible.
        conversation_context.append(
            {
                "id": local_user_id,
                "content": {
                    "text": current_draft,
                    "image": None,
                },
            }
        )
    else:
        current_draft = str(messages[-1]["content"]["text"]).strip()

    return {
        "draft": current_draft,
        "k": k,
        "metadata": {
            "session_id": session_id,
            "index": len(messages) + 1,
            "conversation_date": conversation_date,
            "id": local_user_id,
        },
        "recent_messages": recent_messages,
        "conversation_context": conversation_context,
    }


def discover_topic_directories(data_directory: str | Path) -> List[Path]:
    """Return directories containing the two-day topic fixtures."""

    root = Path(data_directory)
    return sorted(
        directory
        for directory in root.iterdir()
        if directory.is_dir()
        and any(directory.glob("*.jsonl"))
        and any(directory.glob("*_report.md"))
    )


def _read_jsonl(path: Path) -> Iterable[tuple[int, Dict[str, Any]]]:
    with path.open("r", encoding="utf-8") as file:
        for line_number, raw_line in enumerate(file, start=1):
            line = raw_line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"잘못된 JSONL: {path}:{line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"메시지는 JSON 객체여야 합니다: {path}:{line_number}")
            yield line_number, record


def _validate_record(record: Dict[str, Any], path: Path, line_number: int) -> None:
    missing = sorted(REQUIRED_MESSAGE_FIELDS - set(record))
    if missing:
        raise ValueError(f"필수 필드 누락 {missing}: {path}:{line_number}")
    if record["type"] != "message":
        raise ValueError(f"지원하지 않는 type입니다: {path}:{line_number}")
    if not isinstance(record["content"], dict) or not str(
        record["content"].get("text") or ""
    ).strip():
        raise ValueError(f"content.text가 필요합니다: {path}:{line_number}")
    try:
        index = int(record["index"])
    except (TypeError, ValueError) as exc:
        raise ValueError(f"index는 정수여야 합니다: {path}:{line_number}") from exc
    if index < 1:
        raise ValueError(f"index는 1 이상이어야 합니다: {path}:{line_number}")


def _validate_daily_indexes(messages: Iterable[Dict[str, Any]]) -> None:
    indexes_by_date: Dict[str, list[int]] = {}
    for message in messages:
        indexes_by_date.setdefault(
            str(message["conversation_date"]), []
        ).append(int(message["index"]))
    for conversation_date, indexes in indexes_by_date.items():
        expected = list(range(1, len(indexes) + 1))
        if sorted(indexes) != expected:
            raise ValueError(
                f"{conversation_date}의 index가 1부터 연속적이지 않습니다: {indexes}"
            )


def _message_id(record: Dict[str, Any]) -> str:
    speaker_id = str(record["id"])
    date_part = str(record["conversation_date"]).replace("-", "")
    return f"{speaker_id}-msg-{date_part}-{int(record['index']):04d}"
