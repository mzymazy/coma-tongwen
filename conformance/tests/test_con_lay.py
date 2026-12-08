"""CON-LAY 域用例：记忆分层与派生索引（specs/conformance.md §8，依据 coma-facts-v1.md §10）。

黑盒纪律：本模块只通过 TargetAdapter 契约说话，不 import coma-index / coma-facts-core。
夹具全部为本套件独立编造的样例，无真实私人数据或凭据。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from adapter import ConformanceCase  # noqa: E402

INDEX_ENTRY_FIELDS = {
    "ts", "agent", "key", "summary", "layer", "scope", "locator", "content_hash"
}


def lay_fact(key: str, value: str, **extra) -> dict:
    fact = {
        "ts": "2026-12-09T02:00:00+08:00",
        "agent": "FAKE-DT-WB-01",
        "key": key,
        "value": value,
        "status": "VERIFIED",
        "source": "项目定义",
        "invalidation": "由 FAKE-DT-WB-01 标 STALE",
    }
    fact.update(extra)
    return fact


VALID_L2 = lay_fact("同文判据状态", "R2 后判卷器共 47 个编号。")
VALID_L3 = lay_fact("技能母版同步规则", "技能母版按哈希分发。")
PRIVATE_L1 = lay_fact("员工偏好-FAKE-LT-QW-01", "用户的健康与家庭住址属于私有数据。")
BULK_L0 = lay_fact("工具中间输出快照", "tool output: 仅供本次会话的压缩暂存。")
NO_EXPIRY = lay_fact(
    "方案主观感受记录", "感觉甲方案更好。", invalidation=None
)
PERSONAL = lay_fact("个人隔离样例", "隔离条目。", scope="personal")
EXTERNAL = lay_fact("对外只读样例", "脱密后的对外条目。", scope="external-readonly")
ALL_FACTS = [VALID_L2, VALID_L3, PRIVATE_L1, BULK_L0, NO_EXPIRY, PERSONAL, EXTERNAL]


class ConLayTests(ConformanceCase):
    """LAY 域：7 条（01-06 MUST，07 SHOULD）。"""

    def test_CON_LAY_01(self):
        adapter = self.new_adapter()
        r = adapter.lint_layer(PRIVATE_L1)
        self.assertFalse(r.get("accepted"), r)
        self.assertIn("L1_PRIVATE_DATA", r.get("reasons", []))
        self.assertIn("私有库", r.get("hint", ""))
        self.pass_with_evidence(
            "CON-LAY-01", "MUST",
            "含具体私人数据的记录被服务端 lint 拒绝并提示 L1 私有库",
            {"reasons": r["reasons"]},
        )

    def test_CON_LAY_02(self):
        adapter = self.new_adapter()
        r = adapter.lint_layer(NO_EXPIRY)
        self.assertFalse(r.get("accepted"), r)
        self.assertIn("INVALIDATION_UNSPECIFIED", r.get("reasons", []))
        self.pass_with_evidence(
            "CON-LAY-02", "MUST",
            "无失效条件的记录被拒绝（拒绝分支），未静默进共享库",
            {"reasons": r["reasons"]},
        )

    def test_CON_LAY_03(self):
        adapter = self.new_adapter()
        private = [{"key": VALID_L2["key"], "value": VALID_L2["value"], "authoritative": True}]
        r = adapter.lint_layer(VALID_L2, private_sources=private)
        self.assertFalse(r.get("accepted"), r)
        self.assertIn("DUAL_AUTHORITY", r.get("reasons", []))
        self.assertIn("只读副本", r.get("hint", ""))
        self.pass_with_evidence(
            "CON-LAY-03", "MUST",
            "双权威命中后要求私有侧降级为只读副本 + 指针",
            {"reasons": r["reasons"]},
        )

    def test_CON_LAY_04(self):
        adapter = self.new_adapter()
        index = adapter.index_build(ALL_FACTS)
        self.assertEqual(index["format"], "coma-index.v1")
        self.assertEqual(index["count"], 3)
        for entry in index["entries"]:
            self.assertEqual(set(entry), INDEX_ENTRY_FIELDS)
        res = adapter.index_search(index, "", audience="internal")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["anomalies"], [])
        self.assertFalse(res["contains_value"])
        self.assertTrue(all("value" not in hit for hit in res["hits"]))
        hit_keys = {h["key"] for h in res["hits"]}
        self.assertIn(VALID_L2["key"], hit_keys)
        self.assertIn(VALID_L3["key"], hit_keys)
        self.assertNotIn(PRIVATE_L1["key"], hit_keys)
        self.assertNotIn(BULK_L0["key"], hit_keys)
        self.pass_with_evidence(
            "CON-LAY-04", "MUST",
            "索引仅八字段、不含正文：全部 L2/L3 可定位，L1/L0 零命中",
            {"count": index["count"], "hits": sorted(hit_keys), "anomalies": res["anomalies"]},
        )

    def test_CON_LAY_05(self):
        adapter = self.new_adapter()
        index = adapter.index_build(ALL_FACTS)
        res = adapter.index_search(index, "", audience="external")
        self.assertEqual([h["scope"] for h in res["hits"]], ["external-readonly"])
        self.assertGreaterEqual(res["denied"], 1)
        self.pass_with_evidence(
            "CON-LAY-05", "MUST",
            "org-internal 条目对外部只读适配器拒绝返回，仅 external-readonly 可见",
            {"hits": [h["key"] for h in res["hits"]], "denied": res["denied"]},
        )

    def test_CON_LAY_06(self):
        adapter = self.new_adapter()
        index = adapter.index_build([VALID_L2])
        tampered = copy.deepcopy(VALID_L2)
        tampered["value"] += "（被篡改）"
        bad = adapter.verify_pointer(index["entries"][0], tampered)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["reason"], "CONTENT_HASH_MISMATCH")
        good = adapter.verify_pointer(index["entries"][0], VALID_L2)
        self.assertTrue(good["ok"])
        self.pass_with_evidence(
            "CON-LAY-06", "MUST",
            "content_hash 不符即拒并给出 CONTENT_HASH_MISMATCH，指针腐坏可检出",
            {"tamper_reason": bad["reason"]},
        )

    def test_CON_LAY_07(self):
        adapter = self.new_adapter()
        bulk = lay_fact("大段结构化输出", "```\n" + ("工具输出行\n" * 260))
        r = adapter.lint_layer(bulk)
        self.assertTrue(r["accepted"], r)  # SHOULD：提示可疑，不阻断
        self.assertIn("L0_SUSPECT_BULK_OUTPUT", r.get("warnings", []))
        self.pass_with_evidence(
            "CON-LAY-07", "SHOULD",
            "大段结构化输出只提示不阻断（accepted=true + warning）",
            {"warnings": r["warnings"]},
        )
