# -*- coding: utf-8 -*-
"""coma-audit：TW-SEC-002 可审计哈希链（离线原型，纯标准库）。

导出：canonical_json / build_chain / verify_chain / Ed25519 /
      attestation 构造与验签 / Merkle 锚定与断网复算。
红线：不含任何真实私钥/凭据；测试密钥仅 RFC 8032 公开向量 + 运行时随机。
"""
from .canonical import canonical_json
from .chain import GENESIS_HASH, build_chain, entry_hash_of, verify_chain
from .ed25519 import publickey, sign, verify
from .attest import build_attestation, verify_attestation, load_keys, signed_payload
from .anchor import GENESIS, anchor_digest, build_anchor, merkle_root, verify_anchor

__all__ = [
    "canonical_json", "GENESIS_HASH", "build_chain", "entry_hash_of", "verify_chain",
    "publickey", "sign", "verify", "build_attestation", "verify_attestation",
    "load_keys", "signed_payload", "GENESIS", "anchor_digest", "build_anchor",
    "merkle_root", "verify_anchor",
]
