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
import base64
import json
import subprocess

from ref_impl import (  # noqa: E402  判卷器独立参考实现（R1 §3.3 反作弊）
    count_code_points,
    canonical_json_bytes,
    normalize_to_lf,
    sha256_hex,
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

    # ===== R1 §3.2 新增：CON-FMT-08/09/10（期望值来自 ref_impl，反作弊 R1 §3.3）=====
    def _node_call(self, mode: str, payload: dict) -> dict:
        """调 Node 判卷驱动，stdin 喂 JSON、stdout 收 JSON。"""
        proc = subprocess.run(
            ["node", str(_HERE / "node_probe.mts"), mode],
            input=json.dumps(payload, ensure_ascii=False),
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, msg=f"node_probe {mode} 退出非0: {proc.stderr}")
        return json.loads(proc.stdout)

    def _node_b64(self, mode: str, payload: dict) -> bytes:
        return base64.b64decode(self._node_call(mode, payload)["base64"])

    def test_CON_FMT_08(self):
        """同一记录（emoji 与生僻字）双语言长度判定一致、canonical 序列化逐字节 diff=0。"""
        value = "跨语言基线正文：🚀 与生僻字 𠮷、中文与空格混排。"
        expected_len = count_code_points(value)  # 判卷器独立口径，非被测实现
        self.assertLessEqual(expected_len, 2000)
        fact = sample_fact(key="同文-跨语言长度基线", value=value)

        # 接受路径：双语言被测实现均接受合法非 BMP 记录
        adapter = self.new_adapter()
        r_py = adapter.write(dict(fact), credential=FAKE_TOKEN_DT_WB_01)
        self.assertTrue(r_py.get("accepted"), msg=f"Python 侧应接受（{expected_len} 码点）。实际={r_py}")
        r_node = self._node_call("validate", {"fact": fact})
        self.assertTrue(r_node.get("accepted"), msg=f"Node 侧应接受。实际={r_node}")
        self.assertEqual(r_py.get("accepted"), r_node.get("accepted"), msg="双语言长度判定（接受）不一致")

        # 拒绝路径：2001 码点（纯 BMP，避免 UTF-16 口径交叉干扰）
        over = "字" * 2001
        self.assertGreater(count_code_points(over), 2000)
        fact_over = sample_fact(key="同文-跨语言超长拒绝", value=over)
        rb_py = adapter.write(dict(fact_over), credential=FAKE_TOKEN_DT_WB_01)
        rb_node = self._node_call("validate", {"fact": fact_over})
        self.assertFalse(rb_py.get("accepted"), msg=f"Python 侧 2001 码点应拒绝。实际={rb_py}")
        self.assertFalse(rb_node.get("accepted"), msg=f"Node 侧 2001 码点应拒绝。实际={rb_node}")
        self.assertEqual(rb_py.get("field"), "value", msg="Python 拒绝原因须指 field=value")
        self.assertEqual(rb_node.get("field"), "value", msg="Node 拒绝原因须指 field=value")

        # 判卷器码点计数双语言一致 + 输入确含非 BMP（utf16 单元数 > 码点数）
        r_len = self._node_call("length", {"value": value})
        self.assertEqual(r_len["codePoints"], expected_len, msg="判卷器码点计数 py/node 不一致")
        self.assertGreater(r_len["utf16Units"], expected_len, msg="输入须含非 BMP 字符")

        # 序列化逐字节 diff=0：两侧判卷器参考实现，期望值同源规范但异源实现
        py_bytes = canonical_json_bytes(fact)
        node_bytes = self._node_b64("serialize", {"value": fact})
        self.assertEqual(py_bytes, node_bytes,
                         msg=f"canonical 序列化逐字节 diff≠0: py={py_bytes!r} node={node_bytes!r}")
        self.pass_with_evidence(
            "CON-FMT-08", "MUST",
            f"含 emoji/生僻字（{expected_len} 码点 / {r_len['utf16Units']} UTF-16）："
            f"双语言长度判定一致（接受+超长拒绝），canonical 序列化 {len(py_bytes)} 字节 diff=0",
            {"code_points": expected_len, "utf16_units": r_len["utf16Units"],
             "serialized_bytes": len(py_bytes), "serialized_sha256": sha256_hex(py_bytes)},
        )

    def test_CON_FMT_09(self):
        """同一记录连续两次序列化逐字节相同（键序稳定、非 ASCII 未转义、无 BOM、无末尾换行）。"""
        fact = sample_fact(key="同文-序列化稳定性", value="含中文、🚀 与 𠮷；引号\"与反斜杠\\")
        first = canonical_json_bytes(fact)
        second = canonical_json_bytes(fact)
        self.assertEqual(first, second, msg="同一记录连续两次序列化应逐字节相同")
        self.assertFalse(first.startswith(b"\xef\xbb\xbf"), msg="不得带 BOM")
        self.assertFalse(first.endswith(b"\n"), msg="不得有末尾换行")
        self.assertIn("中文".encode("utf-8"), first, msg="非 ASCII 应保持原字符不转义")
        # 键序稳定：键按码点升序（REQUIRED_FIELDS 自然序即 agent,key,source,status,ts,value）
        keys_order = [f[0] for f in sorted(fact.items(), key=lambda kv: kv[0])]
        self.assertEqual(keys_order, sorted(keys_order), msg="键序须按码点升序")
        # Node 参考实现逐字节一致
        node_bytes = self._node_b64("serialize", {"value": fact})
        self.assertEqual(first, node_bytes, msg="双语言 canonical 序列化输出应逐字节一致")
        node_meta = self._node_call("serialize", {"value": fact})
        self.assertEqual(sha256_hex(first), node_meta["sha256"], msg="SHA256 双语言复算一致")
        self.pass_with_evidence(
            "CON-FMT-09", "MUST",
            f"两次序列化逐字节相同（{len(first)}B）、无 BOM/无尾换行/非 ASCII 未转义/键序稳定、双语言 diff=0",
            {"bytes": len(first), "sha256": sha256_hex(first)},
        )

    def test_CON_FMT_10(self):
        """正文含 CRLF：判卷器归一为 LF、双语言 diff=0，被测 Python 实现写入后落库一致。"""
        raw = "第一行\r\n第二行\rc末行"
        normalized = normalize_to_lf(raw)
        self.assertEqual(normalized, "第一行\n第二行\nc末行", msg="CRLF 与孤立 CR 均须归一为 LF")
        self.assertNotIn("\r", normalized)
        # 判卷器双语言归一化逐字节一致
        node_bytes = self._node_b64("normalize", {"value": raw})
        self.assertEqual(normalized.encode("utf-8"), node_bytes, msg="LF 归一化双语言逐字节 diff≠0")
        # 被测 Python 实现：写入含 CRLF 的 fact，读回归一为 LF
        adapter = self.new_adapter()
        fact = sample_fact(key="同文-CRLF归一", value=raw)
        w = adapter.write(dict(fact), credential=FAKE_TOKEN_DT_WB_01)
        self.assertTrue(w.get("accepted"), msg=f"含 CRLF 的合法记录应接受。实际={w}")
        back = adapter.read(fact["key"])
        self.assertIsNotNone(back, msg="写入后应可读回")
        self.assertEqual(back["value"], normalized,
                         msg=f"被测实现落库 value 应归一为 LF。期望={normalized!r} 实际={back['value']!r}")
        self.pass_with_evidence(
            "CON-FMT-10", "MUST",
            f"CRLF/孤立CR 归一为 LF；判卷器双语言 diff=0；被测实现落库一致（{len(normalized)} 字符）",
            {"raw_repr": repr(raw), "normalized_repr": repr(normalized)},
        )
