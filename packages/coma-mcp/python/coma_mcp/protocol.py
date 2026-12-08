"""JSON-RPC 2.0 与 MCP 协议常量（纯标准库）。"""
from __future__ import annotations

from typing import Any

# B3：支持协商的协议版本。首选 2025-11-25；旧版列入 KNOWN 仅为兼容读取，
# 服务端语义（无会话态）一律按首选版本执行，并在 initialize 中如实回报。
PREFERRED_VERSION = "2025-11-25"
KNOWN_VERSIONS = ("2025-11-25", "2025-03-26", "2024-11-05")

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


class RpcError(Exception):
    """可转成 JSON-RPC error 对象的异常。"""

    def __init__(self, code: int, message: str, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


def ok(req_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def err(req_id: Any, code: int, message: str, data: Any = None) -> dict:
    payload: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        payload["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": payload}


def negotiate(requested: str | None) -> dict:
    """版本协商：服务端只实现首选版本语义，回报实际使用的版本。"""
    return {
        "requested": requested,
        "negotiated": PREFERRED_VERSION,
        "supported": PREFERRED_VERSION in (requested, None) or requested in KNOWN_VERSIONS,
        "known": list(KNOWN_VERSIONS),
    }
