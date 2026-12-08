"""P1 命令行判卷器（Python 侧）。

读 packages/coma-facts-core/fixtures/validation_cases.json（双语言共用唯一真相源），
对每条夹具输出一行 `<id> <accept|reject>`，顺序与夹具一致。

用法：python packages/coma-facts-core/python/cli.py
与 ts/cli.mts 的输出必须逐字节一致（双实现行为一致的判据）。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from coma_facts_core import ValidationError, validate_fact  # noqa: E402

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "validation_cases.json"


def main() -> int:
    # 判卷输出必须与 ts/cli.mts 逐字节一致：固定 LF 行尾，禁用 Windows 文本模式翻译
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(newline="\n")
    doc = json.loads(_FIXTURES.read_text(encoding="utf-8"))
    for case in doc["cases"]:
        try:
            validate_fact(case["fact"])
            outcome = "accept"
        except ValidationError:
            outcome = "reject"
        print(f"{case['id']} {outcome}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
