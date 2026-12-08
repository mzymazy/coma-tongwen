# -*- coding: utf-8 -*-
"""导出件 attestation 块构造与验签 —— TW-SEC-002 W2 离线原型。

对应设计稿 audit-trail-design-v0.1.md §2.2 / §2.3：
  coma-facts.v1.json 增加可选 attestation 块（CON-FMT-06 老消费方忽略未知字段）：
    {
      "chain_genesis": "sha256:...",
      "chain_tip": "sha256:...",
      "day_roots": [{"day":"...","root":"sha256:...","anchor_url":"..."}],
      "signer": "LT-QW-01", "key_id": "...", "sig": "ed25519:..."
    }

签名口径（本原型定义，写进验收）：
- 签名输入 = canonical_json(attestation 去掉 sig 字段) 的 UTF-8 字节
- sig 格式 "ed25519:<小写hex 64字节>"
- 密钥注册表 keys.json: {key_id: {"public_key": "<hex>", "worker": "<工号>"}}
  公钥/工号可入版本库；私钥永不入库、不进 git、不进回报。

能力分级（§2.3）：签名是能力分级而非上线门槛——无 sig 的记录照旧可入库
标记为未签名；本模块只负责"有 sig 的导出件"的可验证性，不改写入路径。
"""
import json
from pathlib import Path

try:
    from .canonical import canonical_json
    from . import ed25519
except ImportError:
    from canonical import canonical_json
    import ed25519

__all__ = [
    "build_attestation", "verify_attestation", "load_keys",
    "SIG_PREFIX", "signed_payload",
]

SIG_PREFIX = "ed25519:"


def signed_payload(att: dict) -> bytes:
    """签名/验签统一的载荷：attestation 去掉 sig 后 canonical JSON 的 UTF-8 字节。"""
    unsigned = {k: v for k, v in att.items() if k != "sig"}
    return canonical_json(unsigned).encode("utf-8")


def build_attestation(*, chain_genesis: str, chain_tip: str, day_roots: list,
                      signer: str, key_id: str, seed: bytes) -> dict:
    """构造带签名的 attestation 块。seed 为 32 字节签名私钥种子（调用方注入）。"""
    att = {
        "chain_genesis": chain_genesis,
        "chain_tip": chain_tip,
        "day_roots": day_roots,
        "signer": signer,
        "key_id": key_id,
    }
    pk = ed25519.publickey(seed)
    sig = ed25519.sign(signed_payload(att), seed, pk)
    att["sig"] = SIG_PREFIX + sig.hex()
    return att


def load_keys(path) -> dict:
    """读密钥注册表 {key_id: {public_key, worker}}。"""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def verify_attestation(att: dict, keys: dict) -> dict:
    """验签 attestation，返回结构化结果（不抛异常）。

    检查项：
      1. 必备字段齐全 + 类型正确
      2. sig 前缀与 hex 解码
      3. key_id 已注册
      4. Ed25519 验签（对 canonical 载荷）
    返回 {"ok": bool, "reason": str, "signer": str|None, "key_id": str|None}
    """
    required = ("chain_genesis", "chain_tip", "day_roots", "signer", "key_id", "sig")
    if not isinstance(att, dict):
        return {"ok": False, "reason": "BAD_FORMAT", "signer": None, "key_id": None}
    for k in required:
        if k not in att:
            return {"ok": False, "reason": "MISSING_" + k,
                    "signer": att.get("signer"), "key_id": att.get("key_id")}
    sig_val = att["sig"]
    if not isinstance(sig_val, str) or not sig_val.startswith(SIG_PREFIX):
        return {"ok": False, "reason": "BAD_SIG_PREFIX",
                "signer": att["signer"], "key_id": att["key_id"]}
    try:
        sig = bytes.fromhex(sig_val[len(SIG_PREFIX):])
    except ValueError:
        return {"ok": False, "reason": "BAD_SIG_HEX",
                "signer": att["signer"], "key_id": att["key_id"]}
    entry = keys.get(att["key_id"])
    if not entry or "public_key" not in entry:
        return {"ok": False, "reason": "UNKNOWN_KEY_ID",
                "signer": att["signer"], "key_id": att["key_id"]}
    try:
        pk = bytes.fromhex(entry["public_key"])
    except ValueError:
        return {"ok": False, "reason": "BAD_PUBLIC_KEY",
                "signer": att["signer"], "key_id": att["key_id"]}
    ok = ed25519.verify(sig, signed_payload(att), pk)
    return {"ok": ok, "reason": "OK" if ok else "SIG_MISMATCH",
            "signer": att["signer"], "key_id": att["key_id"]}
