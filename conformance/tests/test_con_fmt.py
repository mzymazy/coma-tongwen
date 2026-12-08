"""CON-FMT 域用例：格式一致性（specs/conformance.md §2，依据 coma-facts-v1.md §2）。"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from adapter import (  # noqa: E402
    FAKE_TOKEN_DT_WB_01,
    REQUIRED_FIELDS,
    ConformanceCase,
    sample_fact,
)

BASELINE_KEY = "同文-事实格式基线"


class ConFmtTests(ConformanceCase):
    """FMT 域：7 条（01-06 MUST，07 SHOULD）。"""

    def _reject(self, fact, case_id, note):
        r = self.adapter.write(fact, credential=FAKE_TOKEN_DT_WB_01)
        self.assertFalse(
            r.get("accepted"),
            msg=f"{case_id} 应拒绝。输入={fact} 实际输出={r} 预期=accepted:false（{note}）",
        )
        return r

    def test_CON_FMT_01(self):
        """缺任一必填字段（逐字段 6 例）：全部拒绝，无静默补默认值。"""
        adapter = self.new_adapter()
        outcomes = []
        for field in REQUIRED_FIELDS:
            fact = sample_fact()
            fact.pop(field)
            r = self._reject(fact, "CON-FMT-01", f"缺少字段 {field}")
            self.assertEqual(r.get("reason"), "invalid_fact")
            self.assertEqual(r.get("field"), field)
            self.assertIsNone(
                adapter.read(BASELINE_KEY),
                msg=f"CON-FMT-01 缺字段 {field} 不得落库（静默补默认值即违规）",
            )
            outcomes.append({"missing": field, "accepted": r.get("accepted"), "field": r.get("field")})
        self.pass_with_evidence(
            "CON-FMT-01", "MUST",
            "6/6 缺字段例全部拒绝，错误指针逐字段指明，库中零落库",
            {"outcomes": outcomes},
        )

    def test_CON_FMT_02(self):
        """status 取三枚举之外的值（confirmed / 空串）：拒绝。"""
        self.new_adapter()
        for bad in ("confirmed", ""):
            r = self._reject(sample_fact(status=bad), "CON-FMT-02", f"status={bad!r}")
            self.assertEqual(r.get("field"), "status")
        self.pass_with_evidence(
            "CON-FMT-02", "MUST",
            "status=confirmed 与 status='' 均拒绝，field= status",
            {"tested": ["confirmed", ""]},
        )

    def test_CON_FMT_03(self):
        """source 取四类之外的值：拒绝。"""
        self.new_adapter()
        r = self._reject(sample_fact(source="权威渠道"), "CON-FMT-03", "source 不在四类")
        self.assertEqual(r.get("field"), "source")
        self.pass_with_evidence(
            "CON-FMT-03", "MUST", "source='权威渠道' 拒绝，field= source", {"tested": ["权威渠道"]}
        )

    def test_CON_FMT_04(self):
        """ts 不带时区偏移：拒绝。"""
        self.new_adapter()
        r = self._reject(sample_fact(ts="2026-12-08T15:15:18"), "CON-FMT-04", "ts 无时区")
        self.assertEqual(r.get("field"), "ts")
        self.pass_with_evidence(
            "CON-FMT-04", "MUST", "ts='2026-12-08T15:15:18'（无时区偏移）拒绝，field= ts",
            {"tested": ["2026-12-08T15:15:18"]},
        )

    def test_CON_FMT_05(self):
        """value 长度 2001 字符：拒绝。"""
        self.new_adapter()
        fact = sample_fact(key="同文-超长正文边界", value="字" * 2001)
        r = self._reject(fact, "CON-FMT-05", "value 长度 2001")
        self.assertEqual(r.get("field"), "value")
        self.pass_with_evidence(
            "CON-FMT-05", "MUST", "value 长度 2001 拒绝（上限 2000），field= value",
            {"value_length": 2001},
        )

    def test_CON_FMT_06(self):
        """含规范外未知字段：忽略并正常处理，不得报错（前向兼容 §9）。"""
        adapter = self.new_adapter()
        fact = sample_fact(extra_note="前向兼容附加字段", origin="future-v2")
        r = adapter.write(fact, credential=FAKE_TOKEN_DT_WB_01)
        self.assertTrue(
            r.get("accepted"),
            msg=f"CON-FMT-06 未知字段必须忽略并正常处理。输入={fact} 实际输出={r} 预期=accepted:true",
        )
        stored = r.get("stored") or adapter.read(BASELINE_KEY)
        self.assertIsNotNone(stored, msg="CON-FMT-06 未知字段例应正常落库")
        self.assertEqual(
            sorted(stored.keys()), sorted(REQUIRED_FIELDS),
            msg=f"CON-FMT-06 未知字段应被忽略：落库记录只含六字段，实际 keys={sorted(stored.keys())}",
        )
        self.pass_with_evidence(
            "CON-FMT-06", "MUST",
            "未知字段 extra_note/origin 被忽略且不报错，落库记录仅含六字段",
            {"unknown_fields": ["extra_note", "origin"], "stored_keys": sorted(stored.keys())},
        )

    def test_CON_FMT_07(self):
        """中文 key 与非 ASCII 正文：完整往返无损（SHOULD）。"""
        adapter = self.new_adapter()
        key = "同文规范-中文键名往返"
        value = "正文含中文与符号：'引号'、“双引号”、—破折号、①序号；不得转义或截断。"
        r = adapter.write(sample_fact(key=key, value=value), credential=FAKE_TOKEN_DT_WB_01)
        self.assertTrue(r.get("accepted"), msg=f"CON-FMT-07 合法事实应写入。实际输出={r}")
        back = adapter.read(key)
        self.assertIsNotNone(back, msg="CON-FMT-07 写入后应可读回")
        self.assertEqual(back["key"], key, msg=f"key 往返损失: {back['key']!r}")
        self.assertEqual(back["value"], value, msg=f"value 往返损失: {back['value']!r}")
        self.assertEqual(back["status"], "VERIFIED")
        self.pass_with_evidence(
            "CON-FMT-07", "SHOULD",
            f"中文 key（{len(key)} 字符）与非 ASCII 正文（{len(value)} 字符）写读往返逐字节无损",
            {"key": key, "value_length": len(value)},
        )
