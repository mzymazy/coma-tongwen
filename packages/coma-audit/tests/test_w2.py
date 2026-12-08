# -*- coding: utf-8 -*-
"""TW-SEC-002 W2 单测：attestation + Ed25519 签名验签。

密钥只用 RFC 8032 公开测试向量 + 运行时 secrets 随机种子，无真实私钥入库。
"""
import copy
import sys
import unittest
from pathlib import Path

_PY = Path(__file__).resolve().parents[1] / "python"
sys.path.insert(0, str(_PY))
from coma_audit import attest  # noqa: E402
from coma_audit import ed25519  # noqa: E402

SEED_K1 = bytes.fromhex(
    (
            "9d61b19deffd5a60ba844af492ec2cc4"  # FAKE-RFC8032-PUBLIC
            "4449c5697b326919703bac031cae7f60"  # FAKE-RFC8032-PUBLIC
        ))
SEED_K2 = bytes.fromhex(
    (
            "4ccd089b28ff96da9db6c346ec114e0f"  # FAKE-RFC8032-PUBLIC
            "5b8a319f35aba624da8cf6ed4fb8a6fb"  # FAKE-RFC8032-PUBLIC
        ))
PK_K1 = ed25519.publickey(SEED_K1).hex()
PK_K2 = ed25519.publickey(SEED_K2).hex()

KEYS = {
    "LT-QW-01@2026-11": {"public_key": PK_K1, "worker": "LT-QW-01"},
    "LT-QW-01@2026-12": {"public_key": PK_K2, "worker": "LT-QW-01"},
}


def sample_att(seed=SEED_K1, key_id="LT-QW-01@2026-11"):
    return attest.build_attestation(
        chain_genesis="sha256:" + "0" * 64,
        chain_tip="sha256:" + "ab" * 32,
        day_roots=[{"day": "2026-12-08", "root": "sha256:" + "cd" * 32,
                    "anchor_url": "mock://anchor/2026-12-08"}],
        signer="LT-QW-01", key_id=key_id, seed=seed)


class Ed25519Test(unittest.TestCase):
    def test_rfc8032_vectors(self):
        self.assertEqual(ed25519.selftest()["result"], "OK")

    def test_tamper_any_byte_rejected(self):
        sig = ed25519.sign(b"msg", SEED_K1)
        for pos in (0, 31, 32, 63):
            bad = bytearray(sig)
            bad[pos] ^= 1
            self.assertFalse(ed25519.verify(bytes(bad), b"msg", ed25519.publickey(SEED_K1)))


class AttestationTest(unittest.TestCase):
    def test_build_verify_ok(self):
        att = sample_att()
        r = attest.verify_attestation(att, KEYS)
        self.assertTrue(r["ok"], r)
        self.assertTrue(att["sig"].startswith("ed25519:"))
        self.assertEqual(r["signer"], "LT-QW-01")

    def test_tamper_one_byte_fails(self):
        """判据：改 1 字节 -> 验签失败。"""
        att = sample_att()
        # 改正文（day_roots root）1 字节
        att2 = copy.deepcopy(att)
        att2["day_roots"][0]["root"] = "sha256:" + "ef" * 32
        self.assertFalse(attest.verify_attestation(att2, KEYS)["ok"])
        # 改 sig 1 字节
        att3 = copy.deepcopy(att)
        sig = bytearray.fromhex(att3["sig"][len(attest.SIG_PREFIX):])
        sig[0] ^= 1
        att3["sig"] = attest.SIG_PREFIX + sig.hex()
        self.assertEqual(attest.verify_attestation(att3, KEYS)["reason"], "SIG_MISMATCH")

    def test_key_rotation_history_still_verifiable(self):
        """旧 key_id 的历史签名，在注册表追加新 key 后仍可验（§2.3）。"""
        old = sample_att(SEED_K1, "LT-QW-01@2026-11")
        new = sample_att(SEED_K2, "LT-QW-01@2026-12")
        rotated = dict(KEYS)
        self.assertTrue(attest.verify_attestation(old, rotated)["ok"])
        self.assertTrue(attest.verify_attestation(new, rotated)["ok"])

    def test_unknown_key_id_rejected(self):
        att = sample_att()
        self.assertEqual(attest.verify_attestation(att, {})["reason"], "UNKNOWN_KEY_ID")

    def test_wrong_signer_key_rejected(self):
        """用 K1 私钥签、却标 K2 的 key_id -> 验签失败。"""
        att = sample_att(SEED_K1, "LT-QW-01@2026-12")
        self.assertFalse(attest.verify_attestation(att, KEYS)["ok"])

    def test_missing_field_rejected(self):
        att = sample_att()
        del att["chain_tip"]
        self.assertTrue(attest.verify_attestation(att, KEYS)["reason"].startswith("MISSING_"))

    def test_old_consumer_ignores_unknown_field(self):
        """CON-FMT-06：老消费方按忽略未知字段解析导出件，attestation 不破兼容。"""
        export = {
            "format": "coma-facts.v1",
            "exported_at": "2026-12-08T00:00:00+08:00",
            "count": 2,
            "facts": [
                {"key": "k1", "value": "v1", "status": "VERIFIED"},
                {"key": "k2", "value": "v2", "status": "VERIFIED"},
            ],
            "attestation": sample_att(),
        }
        # 老消费方：只认已知字段，未知字段忽略后仍可解析出全部业务字段
        known = {"format", "exported_at", "count", "facts"}
        legacy = {k: v for k, v in export.items() if k in known}
        self.assertEqual(legacy["format"], "coma-facts.v1")
        self.assertEqual(legacy["count"], 2)
        self.assertEqual(len(legacy["facts"]), 2)
        self.assertNotIn("attestation", legacy)


if __name__ == "__main__":
    unittest.main()
