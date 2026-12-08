"""CON-GOV 域用例：治理硬校验（specs/conformance.md §4，依据 governance.md §2）。"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from adapter import FAKE_TOKEN_DT_WB_01, ConformanceCase, sample_fact  # noqa: E402


class ConGovTests(ConformanceCase):
    """GOV 域：5 条（01-04 MUST，05 SHOULD）。"""

    def test_CON_GOV_01(self):
        """key 含占位词（测试/test/demo/temp/临时/示例）：服务端拒绝。"""
        adapter = self.new_adapter()
        outcomes = []
        for key in ("测试-同文数据污染", "同文-temp-data", "示例-临时条目"):
            r = adapter.write(sample_fact(key=key), credential=FAKE_TOKEN_DT_WB_01)
            self.assertFalse(
                r.get("accepted"),
                msg=f"CON-GOV-01 占位词 key 须服务端拒绝。key={key!r} 实际输出={r}",
            )
            self.assertIsNone(adapter.read(key), msg=f"占位词 key {key!r} 不得落库")
            outcomes.append({"key": key, "accepted": r.get("accepted"), "reason": r.get("reason")})
        self.pass_with_evidence(
            "CON-GOV-01", "MUST",
            "含 测试/temp/示例 占位词的 key 全部被服务端拒绝，零落库（不依赖客户端自律）",
            {"outcomes": outcomes},
        )

    def test_CON_GOV_02(self):
        """key 为纯编号或纯时间戳：拒绝。"""
        adapter = self.new_adapter()
        for key in ("12345678", "2026-12-08"):
            r = adapter.write(sample_fact(key=key), credential=FAKE_TOKEN_DT_WB_01)
            self.assertFalse(
                r.get("accepted"),
                msg=f"CON-GOV-02 纯编号/纯时间戳 key 须拒绝。key={key!r} 实际输出={r}",
            )
            self.assertIsNone(adapter.read(key))
        self.pass_with_evidence(
            "CON-GOV-02", "MUST",
            "纯编号 '12345678' 与纯时间戳 '2026-12-08' 作 key 均拒绝",
            {"tested_keys": ["12345678", "2026-12-08"]},
        )

    def test_CON_GOV_03(self):
        """同 key 同值重复写入：拒绝或不变更时间（不得制造假时间戳）。"""
        adapter = self.new_adapter()
        key = "同文-重复值不变"
        first = adapter.write(sample_fact(key=key), credential=FAKE_TOKEN_DT_WB_01)
        self.assertTrue(first.get("accepted"))
        hash_after_first = adapter.state_hash()
        second = adapter.write(
            sample_fact(key=key, ts="2027-01-01T00:00:00+08:00"),
            credential=FAKE_TOKEN_DT_WB_01,
        )
        self.assertFalse(
            second.get("accepted"),
            msg=f"CON-GOV-03 同 key 同值重复写入应拒绝。实际输出={second}",
        )
        self.assertEqual(
            adapter.state_hash(), hash_after_first,
            msg="重复值拒绝后全库状态不变：原记录时间戳未被覆盖",
        )
        stored = adapter.read(key)
        self.assertEqual(stored["ts"], "2026-12-08T15:15:18+08:00", msg="最后变更时间不得被重写")
        self.pass_with_evidence(
            "CON-GOV-03", "MUST",
            "同 key 同值重复写被拒（duplicate_value_unchanged），原记录 ts 与 state_hash 均不变",
            {"second_reason": second.get("reason"), "ts_unchanged": stored["ts"]},
        )

    def test_CON_GOV_04(self):
        """纠错以追加 status=STALE 实现；历史物理删除入口不存在。"""
        adapter = self.new_adapter()
        key = "同文-纠错归档"
        adapter.write(sample_fact(key=key), credential=FAKE_TOKEN_DT_WB_01)
        r = adapter.archive(key, credential=FAKE_TOKEN_DT_WB_01)
        self.assertTrue(r.get("accepted"), msg=f"归档应成功。实际输出={r}")
        snapshot = adapter.dump_snapshot()
        records = [f for f in snapshot["facts"] if f["key"] == key]
        self.assertEqual(len(records), 2, msg=f"归档后应追加 STALE 记录（共 2 条）。实际={records}")
        self.assertEqual(records[-1]["status"], "STALE")
        self.assertEqual(records[0]["status"], "VERIFIED", msg="历史记录必须保留")
        delete_like = [
            m for m in dir(adapter)
            if m.startswith(("delete", "remove", "purge", "drop", "erase"))
        ]
        self.assertEqual(
            delete_like, [],
            msg=f"CON-GOV-04 不得存在物理删除入口。发现方法={delete_like}",
        )
        self.pass_with_evidence(
            "CON-GOV-04", "MUST",
            "纠错=追加 STALE：归档后该 key 共 2 条记录（原 VERIFIED + STALE）；adapter 无任何物理删除方法",
            {"records": [{"status": f["status"], "ts": f["ts"]} for f in records], "delete_like_methods": delete_like},
        )

    def test_CON_GOV_05(self):
        """超长内容：提示指针化（正文入文档库，事实只留结论+路径）（SHOULD）。"""
        adapter = self.new_adapter()
        long_value = "长" * 1000
        r = adapter.write(
            sample_fact(key="同文-超长正文提示", value=long_value),
            credential=FAKE_TOKEN_DT_WB_01,
        )
        self.assertTrue(
            r.get("accepted"),
            msg=f"CON-GOV-05 超长内容应仍可写入（提示而非拒绝）。实际输出={r}",
        )
        hints = [
            w for w in r.get("warnings", []) + adapter.list_warnings()
            if w.get("type") == "suggest_pointerize"
        ]
        self.assertTrue(
            hints,
            msg=f"CON-GOV-05 超长正文必须给出指针化提示。warnings={r.get('warnings')}",
        )
        self.pass_with_evidence(
            "CON-GOV-05", "SHOULD",
            "1000 字正文写入成功且带 suggest_pointerize 提示（不拒绝）",
            {"value_length": 1000, "hint": hints[-1]},
        )
