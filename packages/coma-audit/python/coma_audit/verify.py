# -*- coding: utf-8 -*-
"""verify CLI（TW-SEC-002 W1 离线原型）。

用法：
    python coma-audit/verify.py --chain <chain.json>

链文件是 build_chain 输出的 JSON 记录数组（顶层为 list）。
- 校验通过：stdout 打印 "VERIFIED ok checked=<n>"，退出码 0
- 校验失败：stdout 打印 "FAILED seq=<broken_seq> reason=<reason>"，退出码 2
- 读文件失败：stdout 打印 "ERROR ..."，退出码 2
"""

import argparse
import json
import sys

if __package__:
    from .chain import verify_chain
else:
    # 直接以脚本方式运行（python coma-audit/verify.py）时，
    # 脚本所在目录（coma-audit/）位于 sys.path[0]，按平级模块导入。
    from chain import verify_chain

EXIT_OK = 0
EXIT_FAIL = 2


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="coma-audit-verify",
        description="校验 coma-audit 哈希链文件完整性（W1 离线原型，仅标准库）",
    )
    parser.add_argument("--chain", required=True, help="待校验的链 JSON 文件路径")
    args = parser.parse_args(argv)

    try:
        with open(args.chain, "r", encoding="utf-8") as f:
            chain = json.load(f)
    except (OSError, ValueError) as exc:  # ValueError 覆盖 json.JSONDecodeError
        print("ERROR read_chain_failed: {}".format(exc))
        return EXIT_FAIL

    result = verify_chain(chain)
    if result["ok"]:
        print("VERIFIED ok checked={}".format(result["checked"]))
        return EXIT_OK
    print(
        "FAILED seq={} reason={}".format(result["broken_seq"], result["reason"])
    )
    return EXIT_FAIL


if __name__ == "__main__":
    sys.exit(main())
