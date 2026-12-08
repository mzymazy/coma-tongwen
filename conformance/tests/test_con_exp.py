"""CON-EXP 域用例：导出与可携带性（specs/conformance.md §5，依据 coma-facts-v1.md §7）。"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from adapter import REQUIRED_FIELDS, ConformanceCase, sample_fact  # noqa: E402

_TOKEN = "FAKE-DT-WB-01-TOKEN"


class ConExpTests(ConformanceCase):
    """EXP 域：7 条（全部 MUST）。"""

    def _seeded(self, *facts):
        adapter = self.new_adapter()
        for fact in facts:
            r = adapter.write(fact, credential=_TOKEN)
            self.assertTrue(r.get("accepted"), msg=f"种子写入失败: {r}")
        return adapter

    def test_CON_EXP_01(self):
        """导出 coma-facts.v1.json：count 严格等于 facts 数组长度。"""
        adapter = self._seeded(
            sample_fact(key="同文-导出甲", value="第一条"),
            sample_fact(key="同文-导出乙", value="第二条"),
            sample_fact(key="同文-导出丙", value="第三条"),
        )
        doc = adapter.export(adapter.dump_snapshot())
        self.assertEqual(doc["format"], "coma-facts.v1")
        self.assertEqual(
            doc["count"], len(doc["facts"]),
            msg=f"CON-EXP-01 count 须等于 facts 长度。count={doc['count']} len={len(doc['facts'])}",
        )
        self.assertEqual(doc["count"], 3)
        self.pass_with_evidence(
            "CON-EXP-01", "MUST",
            "count == len(facts) == 3，format == coma-facts.v1",
            {"count": doc["count"], "len_facts": len(doc["facts"])},
        )

    def test_CON_EXP_02(self):
        """逐条检查导出件：六字段均非 null，无 field 等旧字段名残留。"""
        adapter = self._seeded(sample_fact(key="同文-导出字段检查", value="字段齐备"))
        doc = adapter.export(adapter.dump_snapshot())
        for i, fact in enumerate(doc["facts"]):
            for name in REQUIRED_FIELDS:
                self.assertIsNotNone(
                    fact.get(name),
                    msg=f"CON-EXP-02 第 {i} 条字段 {name} 不得为 null。fact={fact}",
                )
                self.assertIn(name, fact, msg=f"CON-EXP-02 缺字段 {name}")
            legacy = [k for k in fact.keys() if k not in REQUIRED_FIELDS]
            self.assertEqual(
                legacy, [],
                msg=f"CON-EXP-02 不得有 field 等旧字段名残留。额外字段={legacy}",
            )
        self.pass_with_evidence(
            "CON-EXP-02", "MUST",
            "导出件逐条六字段齐备且非 null，无旧字段名（field 等）残留",
            {"facts_checked": len(doc["facts"])},
        )

    def test_CON_EXP_03(self):
        """导出排序：按 ts 升序。"""
        adapter = self._seeded(
            sample_fact(key="同文-排序晚", value="晚写先", ts="2026-12-09T10:00:00+08:00"),
            sample_fact(key="同文-排序早", value="早写后", ts="2026-12-08T09:00:00+08:00"),
            sample_fact(key="同文-排序中", value="中间", ts="2026-12-08T20:00:00+08:00"),
        )
        doc = adapter.export(adapter.dump_snapshot())
        stamps = [datetime.fromisoformat(f["ts"]) for f in doc["facts"]]
        for i in range(len(stamps) - 1):
            self.assertLessEqual(
                stamps[i], stamps[i + 1],
                msg=f"CON-EXP-03 导出须按 ts 升序。实际序列={[f['ts'] for f in doc['facts']]}",
            )
        self.pass_with_evidence(
            "CON-EXP-03", "MUST",
            "乱序写入（追加序 09T/08T早/08T晚）后导出按时间值升序排列",
            {"exported_order": [f["ts"] for f in doc["facts"]]},
        )

    def test_CON_EXP_04(self):
        """导出→导入 --dry-run：零冲突（全为重复标记），导入前后全库哈希一致。"""
        adapter = self._seeded(
            sample_fact(key="同文-回环甲", value="回环第一条"),
            sample_fact(key="同文-回环乙", value="回环第二条"),
        )
        doc = adapter.export(adapter.dump_snapshot())
        hash_before = adapter.state_hash()
        r = adapter.import_file(doc, apply=False)
        self.assertTrue(r.get("accepted"))
        self.assertFalse(r.get("applied"), msg="dry-run 不得 applied")
        self.assertEqual(
            r.get("conflicts"), [],
            msg=f"CON-EXP-04 导出→导入须零冲突。conflicts={r.get('conflicts')}",
        )
        self.assertEqual(
            len(r.get("duplicates", [])), len(doc["facts"]),
            msg=f"CON-EXP-04 全部条目应为重复标记。duplicates={r.get('duplicates')}",
        )
        self.assertEqual(
            r.get("hash_after"), r.get("hash_before"),
            msg="CON-EXP-04 dry-run 前后全库哈希必须一致",
        )
        self.assertEqual(adapter.state_hash(), hash_before)
        self.pass_with_evidence(
            "CON-EXP-04", "MUST",
            "round-trip dry-run：0 冲突、2/2 重复标记、hash_before==hash_after（全库不变）",
            {"conflicts": len(r.get("conflicts", [])), "duplicates": len(r.get("duplicates", [])),
             "hash_before": r.get("hash_before"), "hash_after": r.get("hash_after")},
        )

    def test_CON_EXP_05(self):
        """同 ts 不同值冲突导入：dry-run 仅输出冲突清单，applied=false，全库哈希不变。"""
        adapter = self._seeded(
            sample_fact(key="同文-冲突甲", value="库内原值"),
            sample_fact(key="同文-冲突乙", value="库内乙值"),
        )
        doc = adapter.export(adapter.dump_snapshot())
        doc["facts"][0]["value"] = "导入侧同 ts 不同值"  # 构造同 key+ts 异 value 冲突
        hash_before = adapter.state_hash()
        r = adapter.import_file(doc, apply=False)
        self.assertFalse(r.get("applied"), msg="冲突导入默认 dry-run，不得 applied")
        conflicts = r.get("conflicts", [])
        self.assertEqual(
            len(conflicts), 1,
            msg=f"CON-EXP-05 冲突清单应恰含 1 条。conflicts={conflicts}",
        )
        self.assertEqual(conflicts[0]["kind"], "ts_value_conflict")
        self.assertEqual(conflicts[0]["key"], "同文-冲突甲")
        self.assertEqual(
            r.get("hash_after"), r.get("hash_before"),
            msg="CON-EXP-05 dry-run 后全库哈希必须逐字节不变",
        )
        self.assertEqual(adapter.state_hash(), hash_before)
        self.pass_with_evidence(
            "CON-EXP-05", "MUST",
            "同 ts 异 value 冲突：dry-run 输出 1 条冲突清单（含双侧哈希），applied=false，全库哈希不变",
            {"conflict": conflicts[0], "applied": r.get("applied")},
        )

    def test_CON_EXP_06(self):
        """导出过程不依赖服务在线：直接对快照离线导出。"""
        adapter = self.new_adapter()  # 全新实例：未执行任何 write，等同服务离线
        snapshot = {
            "producer": "offline-repo",
            "facts": [
                sample_fact(key="同文-离线甲", value="离线导出"),
                sample_fact(key="同文-离线乙", value="离线第二条", ts="2026-12-07T09:00:00+08:00"),
            ],
        }
        doc = adapter.export(snapshot)
        self.assertEqual(doc["count"], 2)
        self.assertEqual(doc["producer"], "offline-repo")
        self.assertEqual(doc["format"], "coma-facts.v1")
        self.pass_with_evidence(
            "CON-EXP-06", "MUST",
            "未做任何写操作（服务离线）的 adapter 直接对传入快照导出成功：count=2、producer=offline-repo",
            {"doc": {k: doc[k] for k in ("format", "producer", "count")}},
        )

    def test_CON_EXP_07(self):
        """未来 format 版本：按 format 字段识别并拒绝，不得误当作 v1 解析。"""
        adapter = self._seeded(sample_fact(key="同文-版本识别", value="基线"))
        future_doc = {
            "format": "coma-facts.v2",
            "exported_at": "2027-01-01T00:00:00+08:00",
            "producer": "future",
            "count": 1,
            "facts": [sample_fact(key="未来字段", value="v2 结构")],
        }
        hash_before = adapter.state_hash()
        r = adapter.import_file(future_doc, apply=False)
        self.assertFalse(
            r.get("accepted"),
            msg=f"CON-EXP-07 未来 format 必须拒绝。实际输出={r}",
        )
        self.assertEqual(r.get("reason"), "unsupported_format")
        self.assertEqual(r.get("format"), "coma-facts.v2")
        self.assertEqual(r.get("duplicates", []), [], msg="不得把 v2 文档当作 v1 解析出重复清单")
        self.assertEqual(r.get("conflicts", []), [], msg="不得把 v2 文档当作 v1 解析出冲突清单")
        self.assertEqual(r.get("hash_after"), hash_before, msg="拒绝后全库状态不变")
        self.pass_with_evidence(
            "CON-EXP-07", "MUST",
            "format='coma-facts.v2' 被识别并拒绝（unsupported_format），零解析、零落库",
            {"reason": r.get("reason"), "format": r.get("format")},
        )
