# -*- coding: utf-8 -*-
"""W1 离线原型单元测试（unittest，仅标准库）。

覆盖验收判据：
- 判据 5：canonical_json 键序无关（扁平与嵌套）、无空格、中文不转义、拒绝 NaN
- 判据 1/2：build_chain 构造规格（长度、seq 连续、链接、创世值）、整链校验通过
- 判据 3：篡改 fact -> 精确指向断裂 seq（HASH_MISMATCH）
- 判据 4：删除中间条目 -> 检出缺条（MISSING_SEQ，指向缺失处 seq）
- CLI（判据 2/3 的退出码与输出）
- fixtures 规格（100 条、key 唯一、ts 递增、status/source 枚举合法）
"""

import importlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG_ROOT = Path(__file__).resolve().parents[1] / "python"  # packages/coma-audit/python
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

import coma_audit  # noqa: E402
canonical_json = coma_audit.canonical_json
build_chain = coma_audit.build_chain
verify_chain = coma_audit.verify_chain
GENESIS_HASH = coma_audit.GENESIS_HASH

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "sample_100.json"
VERIFY_PY = Path(__file__).resolve().parents[1] / "python" / "coma_audit" / "verify.py"

FACTS5 = [
    {"ts": "2026-12-01T08:01:00+08:00", "agent": "LT-QW-01", "key": "fact-001",
     "value": "样例事实一：环境自检通过", "status": "VERIFIED", "source": "实测"},
    {"ts": "2026-12-01T08:02:00+08:00", "agent": "LT-QW-02", "key": "fact-002",
     "value": "样例事实二：依赖清单已核对", "status": "TODO_VERIFY", "source": "文档"},
    {"ts": "2026-12-01T08:03:00+08:00", "agent": "LT-QW-03", "key": "fact-003",
     "value": "样例事实三：冒烟运行退出码为零", "status": "VERIFIED", "source": "实测"},
    {"ts": "2026-12-01T08:04:00+08:00", "agent": "LT-QW-04", "key": "fact-004",
     "value": "样例事实四：离线包清单与派工单一致", "status": "STALE", "source": "推测"},
    {"ts": "2026-12-01T08:05:00+08:00", "agent": "LT-QW-01", "key": "fact-005",
     "value": "样例事实五：时间戳单调性已验证", "status": "VERIFIED", "source": "项目定义"},
]


class CanonicalJsonTest(unittest.TestCase):
    """判据 5：canonical 稳定性。"""

    def test_key_order_independent_flat(self):
        a = {"ts": "2026-12-01T08:01:00+08:00", "agent": "LT-QW-01", "key": "fact-001",
             "value": "中文内容", "status": "VERIFIED", "source": "实测"}
        b = {"source": "实测", "status": "VERIFIED", "value": "中文内容",
             "key": "fact-001", "agent": "LT-QW-01", "ts": "2026-12-01T08:01:00+08:00"}
        self.assertEqual(canonical_json(a), canonical_json(b))

    def test_key_order_independent_nested(self):
        a = {"outer": {"b": 2, "a": 1}, "list": [{"z": 26, "y": 25}], "n": 3}
        b = {"n": 3, "list": [{"y": 25, "z": 26}], "outer": {"a": 1, "b": 2}}
        self.assertEqual(canonical_json(a), canonical_json(b))

    def test_no_whitespace_and_sorted_keys(self):
        out = canonical_json({"b": 1, "a": {"d": 4, "c": 3}})
        self.assertEqual(out, '{"a":{"c":3,"d":4},"b":1}')

    def test_unicode_preserved(self):
        out = canonical_json({"k": "中文"})
        self.assertIn("中文", out)
        self.assertNotIn(chr(92), out)  # 不出现反斜杠（即不做 u 转义）

    def test_rejects_nan_and_infinity(self):
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                canonical_json({"x": bad})


class ChainBuildTest(unittest.TestCase):
    """判据 1：链构造规格。"""

    def test_genesis_hash_value(self):
        self.assertEqual(GENESIS_HASH, "sha256:" + "0" * 64)

    def test_chain_length_and_seq(self):
        chain = build_chain(FACTS5)
        self.assertEqual(len(chain), 5)
        self.assertEqual([r["seq"] for r in chain], [1, 2, 3, 4, 5])

    def test_first_prev_is_genesis(self):
        chain = build_chain(FACTS5)
        self.assertEqual(chain[0]["prev_hash"], GENESIS_HASH)

    def test_links_and_hash_format(self):
        chain = build_chain(FACTS5)
        pattern = re.compile(r"^sha256:[0-9a-f]{64}$")
        prev = GENESIS_HASH
        for rec in chain:
            self.assertRegex(rec["entry_hash"], pattern)
            self.assertEqual(rec["prev_hash"], prev)
            self.assertEqual(rec["fact"], FACTS5[rec["seq"] - 1])
            prev = rec["entry_hash"]

    def test_entry_hashes_key_order_independent(self):
        reversed_facts = [
            {k: fact[k] for k in reversed(list(fact.keys()))} for fact in FACTS5
        ]
        self.assertEqual(
            [r["entry_hash"] for r in build_chain(FACTS5)],
            [r["entry_hash"] for r in build_chain(reversed_facts)],
        )


class ChainVerifyTest(unittest.TestCase):
    """判据 2/3/4：verify_chain 断裂点定位。"""

    def setUp(self):
        self.chain = build_chain(FACTS5)

    def test_ok_chain(self):
        result = verify_chain(self.chain)
        self.assertTrue(result["ok"])
        self.assertIsNone(result["broken_seq"])
        self.assertEqual(result["reason"], "OK")
        self.assertEqual(result["checked"], 5)

    def test_tampered_fact_points_to_exact_seq(self):
        chain = [dict(r) for r in self.chain]
        chain[2]["fact"] = dict(chain[2]["fact"])
        chain[2]["fact"]["value"] = "被篡改的内容"
        result = verify_chain(chain)
        self.assertFalse(result["ok"])
        self.assertEqual(result["broken_seq"], 3)
        self.assertEqual(result["reason"], "HASH_MISMATCH")
        self.assertEqual(result["checked"], 2)

    def test_deleted_middle_reports_missing_seq(self):
        chain = [r for r in self.chain if r["seq"] != 3]
        result = verify_chain(chain)
        self.assertFalse(result["ok"])
        self.assertEqual(result["broken_seq"], 3)
        self.assertEqual(result["reason"], "MISSING_SEQ")
        self.assertEqual(result["checked"], 2)

    def test_tampered_prev_hash(self):
        chain = [dict(r) for r in self.chain]
        chain[1]["prev_hash"] = "sha256:" + "1" * 64
        result = verify_chain(chain)
        self.assertFalse(result["ok"])
        self.assertEqual(result["broken_seq"], 2)
        self.assertEqual(result["reason"], "PREV_MISMATCH")

    def test_first_prev_not_genesis(self):
        chain = [dict(r) for r in self.chain]
        chain[0]["prev_hash"] = "sha256:" + "9" * 64
        result = verify_chain(chain)
        self.assertFalse(result["ok"])
        self.assertEqual(result["broken_seq"], 1)
        self.assertEqual(result["reason"], "PREV_MISMATCH")

    def test_empty_chain_ok(self):
        result = verify_chain([])
        self.assertTrue(result["ok"])
        self.assertEqual(result["broken_seq"], None)
        self.assertEqual(result["reason"], "OK")
        self.assertEqual(result["checked"], 0)

    def test_non_list_rejected(self):
        result = verify_chain({"not": "a list"})
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"], "BAD_FORMAT")


class FixturesTest(unittest.TestCase):
    """fixtures 规格（判据 1 的输入）。"""

    def test_sample_100_shape(self):
        data = json.loads(FIXTURES.read_text(encoding="utf-8"))
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 100)
        keys = [f["key"] for f in data]
        self.assertEqual(len(set(keys)), 100)  # key 唯一
        ts_list = [f["ts"] for f in data]
        self.assertEqual(ts_list, sorted(ts_list))  # ts 递增
        statuses = {"VERIFIED", "TODO_VERIFY", "STALE"}
        sources = {"实测", "文档", "推测", "项目定义"}
        for f in data:
            self.assertIn(f["status"], statuses)
            self.assertIn(f["source"], sources)
            self.assertTrue(f["agent"])
            self.assertTrue(f["value"])

    def test_sample_100_builds_full_chain(self):
        data = json.loads(FIXTURES.read_text(encoding="utf-8"))
        chain = build_chain(data)
        self.assertEqual(len(chain), 100)
        self.assertEqual([r["seq"] for r in chain], list(range(1, 101)))
        result = verify_chain(chain)
        self.assertTrue(result["ok"])
        self.assertEqual(result["checked"], 100)


class VerifyCliTest(unittest.TestCase):
    """CLI 退出码与输出（判据 2/3 的命令行形态）。"""

    def _run_cli(self, chain_obj):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chain.json"
            path.write_text(
                json.dumps(chain_obj, ensure_ascii=False), encoding="utf-8"
            )
            return subprocess.run(
                [sys.executable, str(VERIFY_PY), "--chain", str(path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )

    def test_cli_exit_0_on_ok(self):
        proc = self._run_cli(build_chain(FACTS5))
        self.assertEqual(proc.returncode, 0)
        self.assertIn("VERIFIED ok checked=5", proc.stdout)

    def test_cli_exit_2_on_tamper(self):
        chain = [dict(r) for r in build_chain(FACTS5)]
        chain[2]["fact"] = dict(chain[2]["fact"])
        chain[2]["fact"]["value"] = "被篡改的内容"
        proc = self._run_cli(chain)
        self.assertEqual(proc.returncode, 2)
        self.assertIn("FAILED seq=3 reason=HASH_MISMATCH", proc.stdout)

    def test_cli_exit_2_on_missing_file(self):
        proc = subprocess.run(
            [sys.executable, str(VERIFY_PY), "--chain", "no/such/file.json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("ERROR", proc.stdout)


if __name__ == "__main__":
    unittest.main()
