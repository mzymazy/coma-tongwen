"""P10 coma-index 单测（规范 §10 / CON-LAY 组的实现侧回归）。"""
from __future__ import annotations

import copy
import json
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_PKG = _HERE.parent / "python"
_CORE = _HERE.parent.parent / "coma-facts-core" / "python"
for p in (str(_PKG), str(_CORE)):
    if p not in sys.path:
        sys.path.insert(0, p)

from coma_index import build_index, classify_layer, lint_layer, search, verify_pointer  # noqa: E402

FIXTURE = json.loads((_HERE.parent / "fixtures" / "layer_cases.json").read_text(encoding="utf-8"))
FACTS = FIXTURE["facts"]


class TestLayering(unittest.TestCase):
    def test_01_classify_four_layers(self):
        got = [classify_layer(f) for f in FACTS]
        self.assertEqual(got[:5], ["L2", "L3", "L1", "L0", "L2"])

    def test_02_l1_private_data_rejected(self):
        r = lint_layer(FACTS[2])
        self.assertFalse(r["accepted"])
        self.assertIn("L1_PRIVATE_DATA", r["reasons"])
        self.assertIn("私有库", r["hint"])

    def test_03_missing_invalidation_rejected(self):
        r = lint_layer(FACTS[4])
        self.assertFalse(r["accepted"])
        self.assertIn("INVALIDATION_UNSPECIFIED", r["reasons"])

    def test_04_org_fact_mentioning_health_is_not_l1(self):
        fact = copy.deepcopy(FACTS[0])
        fact["key"] = "医疗科普动画制作任务"
        fact["value"] = "健康科普动画制作流程：失效条件由 DT-WB-01 标 STALE。"
        r = lint_layer(fact)
        self.assertEqual(r["layer"], "L2")
        self.assertTrue(r["accepted"], r)

    def test_05_dual_authority_rejected(self):
        private = [{"key": FACTS[0]["key"], "value": FACTS[0]["value"], "authoritative": True}]
        r = lint_layer(FACTS[0], private_sources=private)
        self.assertFalse(r["accepted"])
        self.assertIn("DUAL_AUTHORITY", r["reasons"])
        self.assertIn("只读副本", r["hint"])

    def test_06_l0_is_warning_only(self):
        r = lint_layer(FACTS[3])
        self.assertFalse(r["accepted"])  # L0 不进库（MUST 判据），但
        self.assertIn("L0_SUSPECT_WORKING_MEMORY", r["warnings"])  # 以提示形态给出

    def test_07_invalid_scope_rejected(self):
        fact = copy.deepcopy(FACTS[0])
        fact["scope"] = "public-write"
        r = lint_layer(fact)
        self.assertIn("INVALID_SCOPE", r["reasons"])


class TestIndex(unittest.TestCase):
    def test_08_index_exact_eight_fields(self):
        idx = build_index(FACTS)
        self.assertEqual(idx["format"], "coma-index.v1")
        self.assertEqual(idx["count"], 3)  # L2 + L3 + external-readonly
        for entry in idx["entries"]:
            self.assertEqual(len(entry), 8)
            self.assertEqual(set(entry), {
                "ts", "agent", "key", "summary", "layer", "scope", "locator", "content_hash"})

    def test_09_no_private_layer_no_body(self):
        idx = build_index(FACTS)
        res = search(idx, "", audience="internal")
        self.assertTrue(res["ok"])
        self.assertEqual(res["anomalies"], [])
        self.assertFalse(res["contains_value"])
        self.assertTrue(all("value" not in hit for hit in res["hits"]))

    def test_10_external_audience_denies_internal(self):
        idx = build_index(FACTS)
        res = search(idx, "", audience="external")
        self.assertEqual(len(res["hits"]), 1)
        self.assertEqual(res["hits"][0]["scope"], "external-readonly")
        self.assertEqual(res["denied"], 2)

    def test_11_pointer_tamper_detected(self):
        idx = build_index(FACTS)
        tampered = copy.deepcopy(FACTS[0])
        tampered["value"] += "（篡改）"
        bad = verify_pointer(idx["entries"][0], tampered)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["reason"], "CONTENT_HASH_MISMATCH")
        good = verify_pointer(idx["entries"][0], FACTS[0])
        self.assertTrue(good["ok"])

    def test_12_summary_code_point_limit(self):
        fact = copy.deepcopy(FACTS[0])
        fact["value"] = "同" * 210 + "。失效条件由 DT-WB-01 标 STALE。"
        idx = build_index([fact])
        self.assertEqual(len(idx["entries"][0]["summary"]), 200)

    def test_13_injected_private_entry_is_anomaly(self):
        idx = build_index(FACTS)
        entry = copy.deepcopy(idx["entries"][0])
        entry["layer"] = "L1"
        idx["entries"].append(entry)
        res = search(idx, "", audience="internal")
        self.assertFalse(res["ok"])
        self.assertIn("LEAKED_PRIVATE_LAYER:" + entry["key"], res["anomalies"])

    def test_14_deterministic_build(self):
        a = build_index(FACTS)
        b = build_index(FACTS)
        self.assertEqual(json.dumps(a, ensure_ascii=False, sort_keys=True),
                         json.dumps(b, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
