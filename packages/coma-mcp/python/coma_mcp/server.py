"""传输层：stdio 与 Streamable HTTP（纯标准库，不依赖 mcp-sdk）。

对 B3 的交代：
    * 不使用 session id；HTTP 侧不设 Cookie、不设 SSE 长连接（单请求单响应）；
    * 客户端 Accept 只给 text/event-stream 时，仍以单条 SSE 事件返回同一份 JSON-RPC 响应；
    * GET /mcp 返回 405（本实现不提供服务端推送流），如实告知而非静默假装支持。
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .dispatcher import Dispatcher
from .protocol import RpcError
from .store import FactStore


def serve_stdio(facts_path: str | Path) -> int:
    disp = Dispatcher(FactStore(facts_path))
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except ValueError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON 解析失败"}}
        else:
            resp = disp.handle(payload)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


def make_handler(facts_path: str | Path):
    disp = Dispatcher(FactStore(facts_path))

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:  # 静默，避免污染测试输出
            return

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send(200, b'{"ok":true}', "application/json; charset=utf-8")
                return
            self._send(405, b'{"error":"use POST /mcp"}', "application/json; charset=utf-8")

        def do_POST(self) -> None:  # noqa: N802
            if not self.path.startswith("/mcp"):
                self._send(404, b'{"error":"not found"}', "application/json; charset=utf-8")
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            raw = self.rfile.read(length) if length else b""
            accept = (self.headers.get("Accept") or "").lower()
            try:
                payload = json.loads(raw.decode("utf-8")) if raw else None
            except ValueError:
                self._send(400, json.dumps({"jsonrpc": "2.0", "id": None,
                                            "error": {"code": -32700, "message": "JSON 解析失败"}},
                                           ensure_ascii=False).encode("utf-8"),
                           "application/json; charset=utf-8")
                return
            resp = disp.handle(payload) if payload is not None else {
                "jsonrpc": "2.0", "id": None,
                "error": {"code": -32600, "message": "空请求体"},
            }
            if resp is None:  # 通知：按 MCP 约定返回 202 无正文
                self.send_response(202)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            data = json.dumps(resp, ensure_ascii=False)
            if "text/event-stream" in accept and "application/json" not in accept:
                body = f"event: message\ndata: {data}\n\n".encode("utf-8")
                self._send(200, body, "text/event-stream; charset=utf-8")
            else:
                self._send(200, data.encode("utf-8"), "application/json; charset=utf-8")

    return Handler


def serve_http(facts_path: str | Path, host: str = "127.0.0.1", port: int = 8761) -> int:
    srv = ThreadingHTTPServer((host, port), make_handler(facts_path))
    print(f"coma-mcp 参考服务端: http://{host}:{port}/mcp  (facts={facts_path})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0
