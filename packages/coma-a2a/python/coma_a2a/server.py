"""传输层：A2A over HTTP（JSON-RPC）+ Agent Card 发现端点（纯标准库）。

端点：
    GET  /.well-known/agent-card.json   Agent Card（公开发现入口）
    POST /a2a                           JSON-RPC（message/send、tasks/get…）
    GET  /health                        存活探针

不做 SSE：`capabilities.streaming=false` 与卡上声明一致，`GET /a2a` 直接 405。
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .adapter import A2AAdapter
from .store import FactStore

CARD_PATH = "/.well-known/agent-card.json"


def make_handler(facts_path: str | Path, card_url: str | None = None):
    adapter = A2AAdapter(FactStore(facts_path), card_url=card_url or "http://127.0.0.1:8762/a2a")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:
            return

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")

        def do_GET(self) -> None:  # noqa: N802
            if self.path == CARD_PATH:
                self._json(200, adapter.card())
                return
            if self.path == "/health":
                self._json(200, {"ok": True})
                return
            self._json(405, {"error": "use POST /a2a"})

        def do_POST(self) -> None:  # noqa: N802
            if not self.path.startswith("/a2a"):
                self._json(404, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            raw = self.rfile.read(length) if length else b""
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else None
            except ValueError:
                self._json(400, {"jsonrpc": "2.0", "id": None,
                                 "error": {"code": -32700, "message": "JSON 解析失败"}})
                return
            resp = adapter.handle(payload) if payload is not None else {
                "jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "空请求体"}}
            if resp is None:
                self.send_response(202)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self._json(200, resp)

    return Handler


def serve_http(facts_path: str | Path, host: str = "127.0.0.1", port: int = 8762) -> int:
    srv = ThreadingHTTPServer((host, port), make_handler(facts_path))
    print(f"coma-a2a 只读适配器: http://{host}:{port}/a2a  "
          f"(card: http://{host}:{port}{CARD_PATH}, facts={facts_path})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
