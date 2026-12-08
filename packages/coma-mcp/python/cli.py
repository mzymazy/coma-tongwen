#!/usr/bin/env python3
"""coma-mcp CLI：把参考服务端跑起来（stdio 或 http）。

用法：
    python packages/coma-mcp/python/cli.py --facts <facts.ndjson> --transport stdio
    python packages/coma-mcp/python/cli.py --facts <facts.ndjson> --transport http --port 8761

注意：本 CLI 只读事实文件，不写、不 push、不碰生产库。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from coma_mcp.server import serve_http, serve_stdio  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="coma-facts 的 MCP 参考服务端（只读）")
    ap.add_argument("--facts", required=True, help="facts.ndjson 路径（只读）")
    ap.add_argument("--transport", choices=("stdio", "http"), default="stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8761)
    ns = ap.parse_args(argv)
    if ns.transport == "stdio":
        return serve_stdio(ns.facts)
    return serve_http(ns.facts, ns.host, ns.port)


if __name__ == "__main__":
    raise SystemExit(main())
