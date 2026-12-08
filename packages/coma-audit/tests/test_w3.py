# -*- coding: utf-8 -*-
"""TW-SEC-002 W3 单测：Merkle 根 + 锚点登记 + 断网复算（含独立子进程）。"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))
from coma_audit import anchor  # noqa: E402
from coma_audit import chain  # noqa: E402

HASHES = ["sha256:" + ("%064x" % i) for i in range(1, 101)]
DAY = "2026-12-08"
URL = "mock://ctlog.example/2026-12-08"
TS = "2026-12-08T23:59:59+08:00"


class MerkleTest(unittest.TestCase):
    def test_empty_is_genesis(self):
        self.assertEqual(anchor.merkle_root([]), anchor.GENESIS)

    def test_single_leaf_is_itself(self):
        self.assertEqual(anchor.merkle_root([HASHES[0]]), HASHES[0])

    def test_even_and_odd_deterministic(self):
        a = anchor.merkle_root(HASHES[:99])
        b = anchor.merkle_root(HASHES[:99])
        self.assertEqual(a, b)
        self.assertNotEqual(a, anchor.merkle_root(HASHES[:100]))

    def test_order_matters(self):
        self.assertNotEqual(anchor.merkle_root(HASHES[:4]),
                            anchor.merkle_root(list(reversed(HASHES[:4]))))


class AnchorTest(unittest.TestCase):
    def test_build_and_offline_verify_ok(self):
        anc = anchor.build_anchor(day=DAY, entry_hashes=HASHES,
                                  anchor_url=URL, anchored_at=TS)
        r = anchor.verify_anchor(anc, HASHES)
        self.assertTrue(r["ok"], r)
        self.assertEqual(anc["entry_count"], 100)

    def test_tampered_any_hash_fails(self):
        anc = anchor.build_anchor(day=DAY, entry_hashes=HASHES,
                                  anchor_url=URL, anchored_at=TS)
        changed = list(HASHES)
        changed[36] = "sha256:" + "f" * 64  # 第 37 条
        self.assertEqual(anchor.verify_anchor(anc, changed)["reason"], "ROOT_MISMATCH")

    def test_tampered_anchor_field_fails(self):
        anc = anchor.build_anchor(day=DAY, entry_hashes=HASHES,
                                  anchor_url=URL, anchored_at=TS)
        anc["anchor_url"] = "mock://evil"
        self.assertEqual(anchor.verify_anchor(anc, HASHES)["reason"], "DIGEST_MISMATCH")

    def test_independent_subprocess_offline_replay(self):
        """独立子进程模拟另机：只读 anchor + hashes 两个文件，无网络/无生产库。"""
        anc = anchor.build_anchor(day=DAY, entry_hashes=HASHES,
                                  anchor_url=URL, anchored_at=TS)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "anchor.json").write_text(json.dumps(anc), encoding="utf-8")
            (td / "hashes.json").write_text(json.dumps(HASHES), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(ROOT / "python" / "coma_audit" / "verify_anchor_cli.py"),
                 "--anchor", str(td / "anchor.json"),
                 "--hashes", str(td / "hashes.json")],
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("ANCHOR VERIFIED", proc.stdout)

            # 篡改一条 entry_hash 后，另机复算必须失败
            bad = list(HASHES)
            bad[36] = "sha256:" + "e" * 64
            (td / "bad_hashes.json").write_text(json.dumps(bad), encoding="utf-8")
            proc2 = subprocess.run(
                [sys.executable, str(ROOT / "python" / "coma_audit" / "verify_anchor_cli.py"),
                 "--anchor", str(td / "anchor.json"),
                 "--hashes", str(td / "bad_hashes.json")],
                capture_output=True, text=True)
            self.assertEqual(proc2.returncode, 2, proc2.stdout)
            self.assertIn("ROOT_MISMATCH", proc2.stdout)

    def test_chain_to_anchor_end_to_end(self):
        """从真实链取 entry_hash -> 锚定 -> 离线复算，端到端。"""
        facts = [{"key": "k%d" % i, "value": "v%d" % i, "status": "VERIFIED"}
                 for i in range(100)]
        ch = chain.build_chain(facts)
        hashes = [rec["entry_hash"] for rec in ch]
        anc = anchor.build_anchor(day=DAY, entry_hashes=hashes,
                                  anchor_url=URL, anchored_at=TS)
        self.assertTrue(anchor.verify_anchor(anc, hashes)["ok"])


if __name__ == "__main__":
    unittest.main()
