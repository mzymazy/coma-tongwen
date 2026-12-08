"""CON-AUD 域用例：可审计哈希链（specs/conformance.md §9，依据设计稿 §6 W1-W4）。

与其余六域不同：审计链是**离线可验证**能力——验证方拿导出件 + attestation + 锚点
即可独立复算，不访问生产库、与服务无信任关系（设计稿 §2/§4）。因此本域直接
判卷参考实现包 coma-audit，不经过 TargetAdapter 契约；这是有意的设计选择，
与 ref_impl.py 作为独立判卷对象的先例一致。

黑盒纪律：用例只调用 coma-audit 的公开函数（canonical/chain/attest/anchor/Ed25519），
夹具为本套件编造的样例 + RFC 8032 公开测试向量；无任何真实私钥/凭据。
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
_ROOT = _HERE.parent
_AUDIT = _ROOT / "packages" / "coma-audit" / "python"
for p in (str(_HERE), str(_AUDIT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from adapter import ConformanceCase  # noqa: E402
from coma_audit import (  # noqa: E402
    GENESIS_HASH, anchor_digest, build_anchor, build_attestation, build_chain,
    merkle_root, publickey, sign, verify, verify_anchor, verify_attestation,
    verify_chain,
)

# RFC 8032 公开测试向量（SECRET KEY，非任何真实私钥）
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
PK_K1 = publickey(SEED_K1).hex()
PK_K2 = publickey(SEED_K2).hex()
KEYS = {
    "AUD-KEY-01@2026-11": {"public_key": PK_K1, "worker": "FAKE-LT-QW-01"},
    "AUD-KEY-01@2026-12": {"public_key": PK_K2, "worker": "FAKE-LT-QW-01"},
}


def facts(n: int) -> list[dict]:
    return [
        {"ts": "2026-12-08T%02d:00:00+08:00" % (i % 24), "agent": "FAKE-DT-WB-01",
         "key": "CON-AUD-%03d" % i, "value": "判卷样例事实 %d" % i,
         "status": "VERIFIED", "source": "项目定义"}
        for i in range(1, n + 1)
    ]


def make_att(seed=SEED_K1, key_id="AUD-KEY-01@2026-11", tip=None):
    return build_attestation(
        chain_genesis=GENESIS_HASH,
        chain_tip=tip or "sha256:" + "ab" * 32,
        day_roots=[{"day": "2026-12-08", "root": "sha256:" + "cd" * 32,
                    "anchor_url": "mock://ctlog/2026-12-08"}],
        signer="FAKE-LT-QW-01", key_id=key_id, seed=seed)


class ConAudTests(ConformanceCase):
    """AUD 域：5 条（全 MUST）。离线可验证，不经 TargetAdapter。"""

    def test_CON_AUD_01(self):
        """链完整性：100 条构造后 verify OK，首条 prev 指向创世哈希。"""
        ch = build_chain(facts(100))
        r = verify_chain(ch)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["checked"], 100)
        self.assertEqual(ch[0]["prev_hash"], GENESIS_HASH)
        self.pass_with_evidence(
            "CON-AUD-01", "MUST",
            "100 条哈希链构造后完整校验通过，首条指向创世哈希",
            {"checked": r["checked"], "genesis": GENESIS_HASH[:20]})

    def test_CON_AUD_02(self):
        """篡改定位：改第 37 条 -> 精确指向 seq=37；删第 37 条 -> MISSING_SEQ。"""
        ch = build_chain(facts(100))
        tampered = copy.deepcopy(ch)
        for rec in tampered:
            if rec["seq"] == 37:
                rec["fact"]["value"] = "TAMPERED-37"
                break
        r1 = verify_chain(tampered)
        self.assertFalse(r1["ok"])
        self.assertEqual(r1["broken_seq"], 37)
        self.assertEqual(r1["reason"], "HASH_MISMATCH")
        deleted = [rec for rec in ch if rec["seq"] != 37]
        r2 = verify_chain(deleted)
        self.assertFalse(r2["ok"])
        self.assertEqual(r2["broken_seq"], 37)
        self.assertEqual(r2["reason"], "MISSING_SEQ")
        self.pass_with_evidence(
            "CON-AUD-02", "MUST",
            "篡改/删除第 37 条均被检出并精确指向 seq=37",
            {"tamper_reason": r1["reason"], "delete_reason": r2["reason"]})

    def test_CON_AUD_03(self):
        """验签：attestation 验签通过；改正文或签名 1 字节 -> 失败。"""
        att = make_att()
        r = verify_attestation(att, KEYS)
        self.assertTrue(r["ok"], r)
        bad = copy.deepcopy(att)
        bad["day_roots"][0]["root"] = "sha256:" + "ef" * 32
        self.assertFalse(verify_attestation(bad, KEYS)["ok"])
        bad2 = copy.deepcopy(att)
        raw = bytearray.fromhex(bad2["sig"][len("ed25519:"):])
        raw[0] ^= 1
        bad2["sig"] = "ed25519:" + raw.hex()
        self.assertEqual(verify_attestation(bad2, KEYS)["reason"], "SIG_MISMATCH")
        self.pass_with_evidence(
            "CON-AUD-03", "MUST",
            "attestation 验签通过，正文/签名各改 1 字节均验签失败",
            {"ok_reason": r["reason"]})

    def test_CON_AUD_04(self):
        """锚定离线复算：另机仅凭 hashes + 锚点离线复算通过；篡改一条 -> ROOT_MISMATCH。"""
        ch = build_chain(facts(100))
        hashes = [rec["entry_hash"] for rec in ch]
        anc = build_anchor(day="2026-12-08", entry_hashes=hashes,
                           anchor_url="mock://ctlog/2026-12-08",
                           anchored_at="2026-12-08T23:59:59+08:00")
        r = verify_anchor(anc, hashes)
        self.assertTrue(r["ok"], r)
        bad = list(hashes)
        bad[36] = "sha256:" + "f" * 64
        self.assertEqual(verify_anchor(anc, bad)["reason"], "ROOT_MISMATCH")
        # 锚点摘要口径独立可复算
        self.assertEqual(
            anchor_digest(day=anc["day"], root=anc["root"],
                          anchor_url=anc["anchor_url"], anchored_at=anc["anchored_at"]),
            anc["anchor_digest"])
        self.pass_with_evidence(
            "CON-AUD-04", "MUST",
            "另机离线复算锚点通过，篡改任一 entry_hash 即 ROOT_MISMATCH",
            {"entry_count": anc["entry_count"], "root": anc["root"][:20]})

    def test_CON_AUD_05(self):
        """密钥轮换后历史仍可验：旧 key_id 签名在注册表追加新 key 后永久可验。"""
        old = make_att(SEED_K1, "AUD-KEY-01@2026-11")
        new = make_att(SEED_K2, "AUD-KEY-01@2026-12")
        self.assertTrue(verify_attestation(old, KEYS)["ok"])
        self.assertTrue(verify_attestation(new, KEYS)["ok"])
        # 冒用他人 key_id 签名必须失败
        wrong = make_att(SEED_K1, "AUD-KEY-01@2026-12")
        self.assertFalse(verify_attestation(wrong, KEYS)["ok"])
        self.pass_with_evidence(
            "CON-AUD-05", "MUST",
            "密钥轮换后旧/新 key 签名均可验，冒用他人 key_id 签名被拒",
            {"key_ids": sorted(KEYS)})
