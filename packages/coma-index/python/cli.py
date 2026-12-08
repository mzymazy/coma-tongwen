#!/usr/bin/env python3
"""P10 coma-index CLI（只读，无写入口）。

用法：
    python packages/coma-index/python/cli.py            # 内置样例自检，输出稳定摘要
    python packages/coma-index/python/cli.py --fixture <json> --query <词>

不联网、不改库；所有输出不含正文（只输出 key/layer/scope 与哈希）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
_CORE = _HERE.parent.parent / "coma-facts-core" / "python"
if str(_CORE) not in sys.path:
    sys.path.insert(0, str(_CORE))

from coma_index import build_index, lint_layer, search, verify_pointer  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="coma-index 只读派生索引")
    parser.add_argument("--fixture", default=str(_HERE.parent.parent / "coma-index" / "fixtures" / "layer_cases.json"))
    parser.add_argument("--query", default="同文")
    args = parser.parse_args()
    fixture = Path(args.fixture)
    facts = json.loads(fixture.read_text(encoding="utf-8"))["facts"]

    lints = [lint_layer(f) for f in facts]
    index = build_index(facts)
    internal = search(index, args.query, audience="internal")
    external = search(index, args.query, audience="external")
    tampered = dict(facts[0])
    tampered["value"] = tampered["value"] + "（被篡改）"
    pointer = verify_pointer(index["entries"][0], tampered)

    print(f"format={index['format']} facts={len(facts)} indexed={index['count']} skipped={len(index['skipped'])}")
    print("layers=" + json.dumps([x["layer"] for x in lints], ensure_ascii=False))
    print("accepted=" + json.dumps([x["accepted"] for x in lints], ensure_ascii=False))
    print(f"query={args.query!r} internal_hits={len(internal['hits'])} external_hits={len(external['hits'])} denied={external['denied']}")
    print(f"leaked_layers={internal['anomalies']} contains_value={internal['contains_value']}")
    print(f"pointer_tamper_ok={pointer['ok']} reason={pointer['reason']}")
    return 0 if internal["ok"] and not pointer["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
