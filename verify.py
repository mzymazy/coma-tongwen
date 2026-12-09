#!/usr/bin/env python3
"""coma-facts-core 一键自检（clone 后一条命令跑完全部十项判据）。

用法：
    python verify.py

工作目录不限：脚本用自身位置定位包根，所有命令以包根为 cwd。

十项判据（全部通过才 exit 0）：
    1. Python 单测         python -m unittest discover -s packages/coma-facts-core/tests -v
    2. Node 单测           node --test packages/coma-facts-core/tests/model.test.mts
    3. 双语言 CLI 一致     python/python/cli.py 与 ts/cli.mts 输出逐字节 diff=0
    4. conformance 判卷    python conformance/runner.py -> verdict=PASS、52/52、exit 0
                           （R1：36→40；R2：40→47；W4：47→52，新增 CON-AUD-01~05）
    5. P10 单测            python -m unittest discover -s packages/coma-index/tests -v
    6. 敏感扫描            CON-SEC-04 已内含；本脚本再独立扫一遍包内文本，0 命中
    7. J1 包内无规范副本    packages/ 与 conformance/ 内不得存在与仓库根规范正文
                           （README.md / docs/*.md / specs/*.md）内容相同的 .md 文件
    8. coma-audit 单测     python -m unittest discover -s packages/coma-audit/tests -v
                           （W4：W1 22 + W2 9 + W3 9 = 40 例）
    9. coma-mcp 单测       python -m unittest discover -s packages/coma-mcp/tests -v
                           （B1 resources / B2 prompts / B3 协议协商与无会话态 / B4 导出件资源，35 例）
   10. coma-a2a 单测       python -m unittest discover -s packages/coma-a2a/tests -v
                           （P5 A2A 只读适配：映射 / Agent Card / 协议码 / 零写入 / 跨实现一致，39 例）

布局（R1 §5 裁决，已发布架构）：包顶层并列，判卷器不 import 被测实现
    packages/coma-facts-core/  P1 数据内核
    packages/coma-index/       P10 只读派生索引（R2）
    packages/coma-audit/       可审计哈希链（W1-W4）
    packages/coma-mcp/         P4 MCP 参考服务端（B1-B4）
    packages/coma-a2a/         P5 A2A 只读适配器（P5）
    conformance/               P8 顶层独立黑盒套件
    verify.py / Makefile / verify.ps1 / .github/workflows/verify.yml  顶层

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

# J1：规范正文的唯一权威在仓库根 README.md / docs/ / specs/；
# 两包代码目录（packages/、conformance/）内不得存在其内容副本。
# 判据写法：扫描两包内所有 .md，逐一与仓库根规范正文比 SHA256，命中即违规。
_SPEC_ROOTS = ("README.md", "docs", "specs")
_CODE_ROOTS = ("packages", "conformance")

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


def _check_j1() -> list[str]:
    """J1（R1 §4）：规范正文唯一权威在仓库根，两包代码目录内不得有副本。

    做法：收集仓库根 README.md / docs/**/*.md / specs/**/*.md 的 SHA256 集合，
    再扫描 packages/ 与 conformance/ 下全部 .md，内容哈希命中即副本。
    注意 conformance/README.md 与 tests/INDEX.md 是测试套件自带文档，
    不与仓库根规范正文逐字节相同，故不会误判。
    """
    canonical: dict[str, str] = {}
    for root in _SPEC_ROOTS:
        p = ROOT / root
        cands = [p] if p.is_file() else (sorted(p.rglob("*.md")) if p.is_dir() else [])
        for c in cands:
            canonical[hashlib.sha256(c.read_bytes()).hexdigest()] = str(c.relative_to(ROOT))

    bad: list[str] = []
    for root in _CODE_ROOTS:
        p = ROOT / root
        if not p.is_dir():
            continue
        for c in sorted(p.rglob("*.md")):
            h = hashlib.sha256(c.read_bytes()).hexdigest()
            if h in canonical:
                bad.append(f"{c.relative_to(ROOT)} == {canonical[h]}")
    return bad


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
              and totals.get("total") == 52
              and totals.get("must_total") == 47
              and totals.get("should_total") == 5
              and totals.get("must_failed") == 0
              and not report_missing(report_if_any(tmp)))
        results.append(("conformance 52/52 verdict=PASS", ok,
                        f"rc={rc} verdict={verdict} totals={totals}"))

        # 5 P10 单测（R2）
        rc, tail = _run(
            [sys.executable, "-m", "unittest", "discover", "-s", "packages/coma-index/tests", "-v"],
            ROOT, tmp / "p10_unittest.txt")
        ok = rc == 0 and "Ran 14 tests" in tail and "OK" in tail
        results.append(("P10 单测 14/14", ok, f"rc={rc}"))

        # 6 敏感扫描
        findings = _scan_sensitive()
        results.append(("敏感扫描 0 命中", not findings,
                        "0 findings" if not findings else f"{len(findings)} findings: {findings[:3]}"))

        # 7 J1：包内无规范正文副本
        bad = _check_j1()
        results.append(("J1 包内无规范正文副本", not bad,
                        "0 copy" if not bad else f"copies: {bad}"))

        # 8 coma-audit 单测（W4）
        rc, tail = _run(
            [sys.executable, "-m", "unittest", "discover", "-s", "packages/coma-audit/tests", "-v"],
            ROOT, tmp / "audit_unittest.txt")
        ok = rc == 0 and "Ran 40 tests" in tail and "OK" in tail
        results.append(("coma-audit 单测 40/40", ok, f"rc={rc}"))

        # 9 coma-mcp 单测（B1 resources / B2 prompts / B3 协议 / B4 导出件资源）
        rc, tail = _run(
            [sys.executable, "-m", "unittest", "discover", "-s", "packages/coma-mcp/tests", "-v"],
            ROOT, tmp / "mcp_unittest.txt")
        ok = rc == 0 and "Ran 35 tests" in tail and "OK" in tail
        results.append(("coma-mcp 单测 35/35", ok, f"rc={rc}"))

        # 10 coma-a2a 单测（P5 A2A 只读适配）
        rc, tail = _run(
            [sys.executable, "-m", "unittest", "discover", "-s", "packages/coma-a2a/tests", "-v"],
            ROOT, tmp / "a2a_unittest.txt")
        ok = rc == 0 and "Ran 39 tests" in tail and "OK" in tail
        results.append(("coma-a2a 单测 39/39", ok, f"rc={rc}"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("=" * 64)
    print("coma-facts-core 一键自检")
    print("=" * 64)
    for label, ok, note in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {label:<34} {note}")
    all_ok = all(ok for _, ok, _ in results)
    print("-" * 64)
    total = len(results)
    passed = sum(1 for _, ok, _ in results if ok)
    print((f"ALL PASS — {passed}/{total} 判据通过" if all_ok else f"FAILED — {passed}/{total} 通过，见上方 FAIL 项"))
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
