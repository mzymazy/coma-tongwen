#!/usr/bin/env python3
"""coma-a2a CLI：把只读适配器跑起来，或导出 Agent Card / 任务视图。

用法：
    python packages/coma-a2a/python/cli.py --facts <facts.ndjson> --card
    python packages/coma-a2a/python/cli.py --facts <facts.ndjson> --tasks
    python packages/coma-a2a/python/cli.py --facts <facts.ndjson> --serve --port 8762

只读：不写事实库、不落任何中间状态。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from coma_a2a.adapter import A2AAdapter  # noqa: E402
from coma_a2a.server import serve_http  # noqa: E402
from coma_a2a.store import FactStore  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="coma-facts 的 A2A 只读适配器（P5 参考实现）")
    ap.add_argument("--facts", required=True, help="facts.ndjson 路径（只读）")
    ap.add_argument("--card", action="store_true", help="打印 Agent Card")
    ap.add_argument("--tasks", action="store_true", help="打印由库内线程派生的任务视图")
    ap.add_argument("--serve", action="store_true", help="启动 HTTP 服务")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8762)
    ap.add_argument("--url", default=None, help="Agent Card 里对外声明的 url")
    ns = ap.parse_args(argv)

    if ns.serve:
        return serve_http(ns.facts, ns.host, ns.port)

    adapter = A2AAdapter(FactStore(ns.facts), card_url=ns.url or f"http://{ns.host}:{ns.port}/a2a")
    if ns.card:
        print(json.dumps(adapter.card(), ensure_ascii=False, indent=2))
        return 0
    if ns.tasks:
        print(json.dumps(adapter.list_tasks(), ensure_ascii=False, indent=2))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
