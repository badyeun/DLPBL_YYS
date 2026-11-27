"""Local web frontend server for UnderTone.

Run:
    python front_end/server.py --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

from message_store import MessageStore, PageCursor


ROOT = Path(__file__).resolve().parents[1]
STATIC_ROOT = Path(__file__).resolve().parent / "static"
DATA_ROOT = ROOT / "data"
PYTHON_BACKEND_URL = os.environ.get("PYTHON_BACKEND_URL", "http://127.0.0.1:8001")
STORE = MessageStore(DATA_ROOT)


class WebHandler(BaseHTTPRequestHandler):
    server_version = "UnderToneWebFrontend/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[front_end] {self.address_string()} - {fmt % args}")

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, path: Path, content_type: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON body: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        return payload

    def do_OPTIONS(self) -> None:
        self._send_json(204, {})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path in ("/", "/index.html"):
                self._send_file(STATIC_ROOT / "index.html", "text/html; charset=utf-8")
                return
            if path == "/app.js":
                self._send_file(STATIC_ROOT / "app.js", "application/javascript; charset=utf-8")
                return
            if path == "/style.css":
                self._send_file(STATIC_ROOT / "style.css", "text/css; charset=utf-8")
                return
            if path == "/api/health":
                self._send_json(200, {"ok": True, "service": "front_end", "python_backend_url": PYTHON_BACKEND_URL})
                return
            if path == "/api/messages":
                qs = parse_qs(parsed.query)
                limit = int((qs.get("limit") or [30])[0])
                before_date = (qs.get("before_date") or [None])[0]
                before_index_raw = (qs.get("before_index") or [None])[0]
                before_index = int(before_index_raw) if before_index_raw else None
                self._send_json(200, STORE.list_messages(limit=limit, cursor=PageCursor(before_date, before_index)))
                return
            if path.startswith("/media/"):
                self._send_media(path)
                return
            self._send_json(404, {"ok": False, "error": "not_found", "path": path})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "internal_error", "detail": str(exc)})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            payload = self._read_json()
            if path == "/api/messages":
                self._handle_create_message(payload)
                return
            if path == "/api/recommendations":
                self._handle_recommendations(payload)
                return
            self._send_json(404, {"ok": False, "error": "not_found", "path": path})
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": "bad_request", "detail": str(exc)})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "internal_error", "detail": str(exc)})

    def _handle_create_message(self, payload: Dict[str, Any]) -> None:
        text = str(payload.get("text") or "").strip()
        image = payload.get("image") if isinstance(payload.get("image"), dict) else None
        if not text and not image:
            raise ValueError("text or image is required")
        sender = payload.get("sender", {}) if isinstance(payload.get("sender"), dict) else {}
        sender_id = str(sender.get("id") or "user_a")
        sender_name = str(sender.get("display_name") or ("나" if sender_id == "user_a" else "상대"))
        sender_role = str(sender.get("role") or ("local" if sender_id == "user_a" else "remote"))

        message, day_file = STORE.append_message(
            text=text,
            image=image,
            sender_id=sender_id,
            sender_name=sender_name,
            sender_role=sender_role,
            client_created_at=payload.get("client_created_at"),
        )
        backend_payload = {
            "metadata": {
                **STORE.today_metadata(),
                "day_file": str(day_file),
                "message_event": "created",
            },
            "message": message,
        }
        backend_result = post_json(f"{PYTHON_BACKEND_URL}/memory/update", backend_payload)
        self._send_json(201, {"ok": True, "message": message, "python_backend": backend_result})

    def _handle_recommendations(self, payload: Dict[str, Any]) -> None:
        draft = str(payload.get("draft") or "")
        if not draft.strip():
            self._send_json(200, {"ok": True, "skipped": True, "reason": "empty_draft"})
            return
        try:
            k = int(payload.get("k", 2))
        except (TypeError, ValueError):
            k = 2
        metadata = payload.get("metadata", {}) if isinstance(payload.get("metadata"), dict) else {}
        backend_payload = {
            "draft": draft,
            "k": k,
            "id": "user_a",
            "recent_messages": [
                {"message_id": message["id"], "text": message["content"].get("text", "")}
                for message in STORE.list_messages(limit=50)["messages"]
            ],
            "metadata": {
                **STORE.today_metadata(),
                **metadata,
            },
        }
        backend_result = post_json(f"{PYTHON_BACKEND_URL}/recommendations", backend_payload)
        status = 200 if backend_result.get("ok") else 502
        self._send_json(status, backend_result)

    def _send_media(self, request_path: str) -> None:
        rel = request_path.removeprefix("/media/")
        target = (DATA_ROOT / rel).resolve()
        if DATA_ROOT.resolve() not in target.parents and target != DATA_ROOT.resolve():
            self._send_json(403, {"ok": False, "error": "forbidden"})
            return
        if not target.exists() or not target.is_file():
            self._send_json(404, {"ok": False, "error": "media_not_found"})
            return
        suffix = target.suffix.lower()
        content_type = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".gif": "image/gif",
            ".webp": "image/webp",
        }.get(suffix, "application/octet-stream")
        self._send_file(target, content_type)


def post_json(url: str, payload: Dict[str, Any], timeout: float = 120.0) -> Dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {"ok": True}
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        return {"ok": False, "error": "python_backend_http_error", "status": exc.code, "detail": detail}
    except URLError as exc:
        return {"ok": False, "error": "python_backend_unavailable", "detail": str(exc.reason)}
    except Exception as exc:
        return {"ok": False, "error": "python_backend_call_failed", "detail": str(exc)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the UnderTone local web frontend server.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8000, type=int)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), WebHandler)
    print(f"front_end listening on http://{args.host}:{args.port}")
    print(f"python backend target: {PYTHON_BACKEND_URL}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nfront_end stopping")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
