# -*- coding: utf-8 -*-
"""W3 断网锚点复算 CLI —— 模拟"另一台机器"离线验收。

用法：
    python verify_anchor_cli.py --anchor <anchor.json> --hashes <hashes.json>

hashes.json 为另一台机器上从链文件提取的 entry_hash 列表（顶层 list）。
本 CLI 只读这两个文件、不联网、不访问生产库。
- 通过：stdout "ANCHOR VERIFIED ..."，退出 0
- 失败：stdout "ANCHOR FAILED reason=..."，退出 2
"""
import argparse
import json
import sys

try:
    from .anchor import verify_anchor
except ImportError:
    from anchor import verify_anchor


def main(argv=None):
    ap = argparse.ArgumentParser(prog="coma-audit-anchor-verify")
    ap.add_argument("--anchor", required=True)
    ap.add_argument("--hashes", required=True)
    args = ap.parse_args(argv)
    try:
        anchor = json.load(open(args.anchor, encoding="utf-8"))
        hashes = json.load(open(args.hashes, encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print("ANCHOR ERROR {}".format(exc))
        return 2
    r = verify_anchor(anchor, hashes)
    if r["ok"]:
        print("ANCHOR VERIFIED day={} entries={} root={}".format(
            anchor["day"], anchor.get("entry_count", "?"), anchor["root"][:32]))
        return 0
    print("ANCHOR FAILED reason={}".format(r["reason"]))
    return 2


if __name__ == "__main__":
    sys.exit(main())
