"""P8 conformance runner：跑全部八域 52 条用例，输出结构化 JSON 报告。

用法（工作目录 = work/tongwen-core）：
    python conformance/runner.py                 # 报告打到 stdout，退出码即判卷结果
    python conformance/runner.py > report.json   # 落盘存档
    COMA_TARGET_ADAPTER=my_adapter python conformance/runner.py   # 换被测目标

退出码：0 = 全部 MUST 用例 PASS；1 = 任一 MUST 用例 FAIL 或用例缺失；2 = 结构异常。
SHOULD 用例（FMT-07 / STM-07 / GOV-05 / CLS-06 / LAY-07）失败不影响退出码，但会列入
should_unmet_ids，报告与自述中必须声明。
"""

from __future__ import annotations

import io
import json
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for p in (str(_HERE), str(_HERE / "tests")):
    if p not in sys.path:
        sys.path.insert(0, p)

from adapter import EVIDENCE, get_adapter  # noqa: E402

#: 八域测试模块（与 specs/conformance.md 表格一一对应）
TEST_MODULES = [
    ("FMT", "test_con_fmt"),
    ("STM", "test_con_stm"),
    ("GOV", "test_con_gov"),
    ("EXP", "test_con_exp"),
    ("CLS", "test_con_cls"),
    ("SEC", "test_con_sec"),
    ("LAY", "test_con_lay"),
    ("AUD", "test_con_aud"),
]

#: 52 条用例 = FMT 10 + STM 7 + GOV 5 + EXP 8 + CLS 6 + SEC 4 + LAY 7 + AUD 5
#: R1 §3.2 新增 FMT-08/09/10、EXP-08（+4）；R2 §3 新增 LAY-01~07（+7）；
#: W4 新增 AUD-01~05（+5，离线可审计链）。
#: 全部按表格实数建用例，不删不并。历史：36 → 40 → 47 → 52。
ALL_CASE_IDS = [f"CON-{dom}-{i:02d}" for dom, n in
                (("FMT", 10), ("STM", 7), ("GOV", 5), ("EXP", 8), ("CLS", 6),
                 ("SEC", 4), ("LAY", 7), ("AUD", 5))
                for i in range(1, n + 1)]

#: SHOULD 用例：不影响合格判定，未满足须在报告与自述中声明
SHOULD_CASES = {"CON-FMT-07", "CON-STM-07", "CON-GOV-05", "CON-CLS-06", "CON-LAY-07"}

DOMAINS = ("FMT", "STM", "GOV", "EXP", "CLS", "SEC", "LAY", "AUD")


def _method_name(case_id: str) -> str:
    return "test_" + case_id.replace("-", "_")


def _flatten(suite: unittest.TestSuite) -> list:
    out = []
    for item in suite:
        if item is None:
            continue
        if isinstance(item, unittest.TestSuite):
            out.extend(_flatten(item))
        elif hasattr(item, "id"):
            out.append(item)
    return out


def run_all(adapter=None) -> dict:
    """跑全部用例并产出 JSON 报告（dict）。"""
    if adapter is None:
        adapter = get_adapter()
    EVIDENCE.reset()
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for _, module_name in TEST_MODULES:
        suite.addTests(loader.loadTestsFromName(module_name))

    # 必须先算 executed：TextTestRunner.run() 会消费 suite（跑完清空），之后 flatten 得到空集
    executed = {t.id().rsplit(".", 1)[-1] for t in _flatten(suite)}

    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
    failed = {t.id().rsplit(".", 1)[-1] for t, _ in result.failures}
    errored = {t.id().rsplit(".", 1)[-1] for t, _ in result.errors}
    skipped = {t.id().rsplit(".", 1)[-1] for t, _ in result.skipped}

    rows = []
    must_failed: list[str] = []
    should_unmet: list[str] = []
    missing: list[str] = []
    for case_id in ALL_CASE_IDS:
        level = "SHOULD" if case_id in SHOULD_CASES else "MUST"
        method = _method_name(case_id)
        if method not in executed:
            status = "MISSING"
            missing.append(case_id)
        elif method in failed or method in errored:
            status = "FAIL"
        elif method in skipped:
            status = "SKIP"
        else:
            status = "PASS"
        rec = EVIDENCE.by_id(case_id)
        rows.append({
            "id": case_id,
            "level": level,
            "status": status,
            "evidence": rec["evidence"] if rec else "(无证据记录：用例未调用 pass_with_evidence)",
            "detail": rec["detail"] if rec else {},
            "exit_code": {"PASS": 0, "FAIL": 1, "SKIP": 2, "MISSING": 2}[status],
        })
        if level == "MUST" and status != "PASS":
            must_failed.append(case_id)
        if level == "SHOULD" and status != "PASS":
            should_unmet.append(case_id)

    domains = {
        dom: [r for r in rows if r["id"].startswith(f"CON-{dom}-")]
        for dom in DOMAINS
    }
    return {
        "format": "coma-facts-conformance-report.v1",
        "adapter": type(adapter).__module__ + "." + type(adapter).__name__,
        "generated_at": None,
        "case_count_note": "W4 后共 52 条（FMT10+STM7+GOV5+EXP8+CLS6+SEC4+LAY7+AUD5），编号 52 / MUST 47 / SHOULD 5；R1 新增 FMT-08/09/10、EXP-08，R2 新增 LAY-01~07，W4 新增 AUD-01~05",
        "domains": domains,
        "totals": {
            "total": len(rows),
            "must_total": sum(1 for r in rows if r["level"] == "MUST"),
            "must_failed": len(must_failed),
            "should_total": sum(1 for r in rows if r["level"] == "SHOULD"),
            "should_unmet": len(should_unmet),
            "passed": sum(1 for r in rows if r["status"] == "PASS"),
            "failed": sum(1 for r in rows if r["status"] == "FAIL"),
            "skipped": sum(1 for r in rows if r["status"] == "SKIP"),
        },
        "must_failed_ids": must_failed,
        "should_unmet_ids": should_unmet,
        "missing_ids": missing,
        "verdict": "PASS" if not must_failed and not missing else "FAIL",
    }


def main() -> int:
    report = run_all()
    report["generated_at"] = _now_iso()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["verdict"] == "PASS" else 1


def _now_iso() -> str:
    from datetime import datetime, timedelta, timezone

    tz = timezone(timedelta(hours=8))
    return datetime.now(tz).strftime("%Y-%m-%dT%H:%M:%S+08:00")


if __name__ == "__main__":
    raise SystemExit(main())
