#!/usr/bin/env python3
"""coma-facts-core 一键自检（clone 后一条命令跑完全部六项判据）。

用法：
    python verify.py

工作目录不限：脚本用自身位置定位包根，所有命令以包根为 cwd。

六项判据（全部通过才 exit 0）：
    1. Python 单测         python -m unittest discover -s packages/coma-facts-core/tests -v
    2. Node 单测           node --test packages/coma-facts-core/tests/model.test.mts
    3. 双语言 CLI 一致     python/python/cli.py 与 ts/cli.mts 输出逐字节 diff=0
    4. conformance 判卷    python conformance/runner.py -> verdict=PASS、36/36、exit 0
    5. 敏感扫描            CON-SEC-04 已内含；本脚本再独立扫一遍包内文本，0 命中
    6. specs 五份 md5      与发布基线逐字节一致

设计说明（重要）：
    所有中间报告写系统临时目录（tempfile.mkdtemp），结束即删，绝不落进包内。
    原因：CON-SEC-04 会扫描包根全部文本找高熵长串；若把 runner 的 JSON
    报告（内含哈希值）落进包里，会在下次运行时被自己的报告误伤。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# 发布基线：specs 五份 md5（32 位 hex，LF 文本）
SPECS_MD5_BASELINE = {
    "README.md": "66e7f3f77a29134832408b0c74782ba7",
    "architecture-tongwen-v1.md": "74e7515d90a27ac68536ae8c25737ba3",
    "coma-facts-v1.md": "c9287110714463992bb6b6d4a1f0ae09",
    "conformance.md": "88cf5428b6f72b6c9b606b62f1e5bd21",
    "governance.md": "1853b704a828d888c3c22fbe403e117b",
}

# 敏感串形态（与 conformance 用例同口径；FAKE- 前缀一律白名单）
_LONG_RANDOM_RE = re.compile(r"\b[A-Za-z0-9]{40,}\b")
_KV_SECRET_RE = re.compile(
    r"(?i)\b(token|secret|password|passwd|api[_-]?key|credential)\s*[:=]\s*[A-Za-z0-9+/_.-]{12,}"
)
_TEXT_SUFFIXES = {".py", ".mts", ".md", ".json", ".txt", ".ts", ".ps1", ".yml", ".cfg"}


def _run(cmd: list[str], cwd: Path, out_path: Path) -> tuple[int, str]:
    """执行一条命令，stdout+stderr 落到临时目录的 out_path，返回 (rc, 摘要)。"""
    with out_path.open("w", encoding="utf-8") as fh:
        proc = subprocess.run(cmd, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT)
    tail = out_path.read_text(encoding="utf-8", errors="replace")[-400:]
    return proc.returncode, tail


def _scan_sensitive() -> list[str]:
    """独立扫包内文本，返回疑似真实凭据的命列表（FAKE- 白名单）。"""
    findings: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if "__pycache__" in path.parts or path.is_dir():
            continue
        if path.suffix.lower() not in _TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for regex in (_LONG_RANDOM_RE, _KV_SECRET_RE):
            for m in regex.finditer(text):
                hit = m.group(0)
                if "FAKE-" in hit or "FAKE_" in hit:
                    continue
                findings.append(f"{path.relative_to(ROOT)}: {hit[:48]}")
    return findings


def main() -> int:
    results: list[tuple[str, bool, str]] = []
    tmp = Path(tempfile.mkdtemp(prefix="coma-facts-verify-"))
    try:
        # 1 Python 单测
        rc, tail = _run(
            [sys.executable, "-m", "unittest", "discover", "-s", "packages/coma-facts-core/tests", "-v"],
            ROOT, tmp / "py_unittest.txt")
        ok = rc == 0 and "Ran 10 tests" in tail and "OK" in tail
        results.append(("Python 单测 10/10", ok, f"rc={rc}"))

        # 2 Node 单测
        rc, tail = _run(["node", "--test", "packages/coma-facts-core/tests/model.test.mts"],
                        ROOT, tmp / "node_test.txt")
        ok = rc == 0 and "# pass 10" in tail and "# fail 0" in tail
        results.append(("Node 单测 10/10", ok, f"rc={rc}"))

        # 3 双语言 CLI 逐字节一致
        c_py, _ = _run([sys.executable, "packages/coma-facts-core/python/cli.py"],
                       ROOT, tmp / "py.txt")
        c_ts, _ = _run(["node", "packages/coma-facts-core/ts/cli.mts"],
                       ROOT, tmp / "ts.txt")
        py_bytes = (tmp / "py.txt").read_bytes()
        ts_bytes = (tmp / "ts.txt").read_bytes()
        ok = c_py == 0 and c_ts == 0 and py_bytes == ts_bytes and len(py_bytes.splitlines()) >= 10
        results.append(("双语言 CLI 输出逐字节一致", ok,
                        f"py_rc={c_py} ts_rc={c_ts} diff={'0' if py_bytes == ts_bytes else 'NONZERO'}"))

        # 4 conformance 判卷
        rc, tail = _run([sys.executable, "conformance/runner.py"], ROOT, tmp / "runner.json")
        verdict = "?"
        totals: dict = {}
        try:
            report = json.loads((tmp / "runner.json").read_text(encoding="utf-8"))
            verdict = report.get("verdict", "?")
            totals = report.get("totals", {})
        except (ValueError, OSError):
            pass
        ok = (rc == 0 and verdict == "PASS"
              and totals.get("total") == 36
              and totals.get("must_failed") == 0
              and not report_missing(report_if_any(tmp)))
        results.append(("conformance 36/36 verdict=PASS", ok,
                        f"rc={rc} verdict={verdict} totals={totals}"))

        # 5 敏感扫描
        findings = _scan_sensitive()
        results.append(("敏感扫描 0 命中", not findings,
                        "0 findings" if not findings else f"{len(findings)} findings: {findings[:3]}"))

        # 6 specs md5
        bad = []
        spec_dir = ROOT / "specs"
        for name, expected in SPECS_MD5_BASELINE.items():
            p = spec_dir / name
            if not p.is_file():
                bad.append(f"{name}: MISSING")
                continue
            actual = hashlib.md5(p.read_bytes()).hexdigest()
            if actual != expected:
                bad.append(f"{name}: {actual}")
        results.append(("specs 五份 md5 不变", not bad,
                        "5/5 match" if not bad else f"mismatch: {bad}"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 64)
    print("coma-facts-core 一键自检")
    print("=" * 64)
    for label, ok, note in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {label:<34} {note}")
    all_ok = all(ok for _, ok, _ in results)
    print("-" * 64)
    print(("ALL PASS — 6/6 判据通过" if all_ok else "FAILED — 见上方 FAIL 项"))
    return 0 if all_ok else 1


def report_if_any(tmp: Path):
    p = tmp / "runner.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None


def report_missing(report) -> bool:
    return bool(report and report.get("missing_ids"))


if __name__ == "__main__":
    sys.exit(main())
