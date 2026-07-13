"""HTTP API server for the dummy Python backend.

Run:
    python python_backend/app.py --host 127.0.0.1 --port 8001
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Tuple
from urllib.parse import urlparse

from undertone import UnderTone


AGENT = UnderTone()


def json_bytes(payload: Dict[str, Any], status: int = 200) -> Tuple[int, bytes]:
    return status, json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")


class PythonBackendHandler(BaseHTTPRequestHandler):
    server_version = "UnderTonePythonBackend/0.1"

    def log_message(self, fmt: str, *args: Any) -> None:  # quieter local logs
        print(f"[python_backend] {self.address_string()} - {fmt % args}")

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
        path = urlparse(self.path).path
        if path == "/health":
            self._send_json(200, {"ok": True, "service": "python_backend", "agent": AGENT.agent_id})
            return
        self._send_json(404, {"ok": False, "error": "not_found", "path": path})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            payload = self._read_json()
            if path == "/memory/update":
                self._send_json(200, AGENT.update_rag_filesystem(payload))
                return
            if path == "/recommendations":
                self._send_json(200, AGENT.recommend_from_draft(payload))
                return
            self._send_json(404, {"ok": False, "error": "not_found", "path": path})
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": "bad_request", "detail": str(exc)})
        except Exception as exc:  # defensive boundary for local prototype
            self._send_json(500, {"ok": False, "error": "internal_error", "detail": str(exc)})


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the UnderTone dummy Python backend.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8001, type=int)
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), PythonBackendHandler)
    print(f"python_backend listening on http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\npython_backend stopping")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
