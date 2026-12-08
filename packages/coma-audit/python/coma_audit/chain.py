# -*- coding: utf-8 -*-
"""记录级哈希链构造与校验（TW-SEC-002 W1 离线原型）。

对应设计稿 audit-trail-design-v0.1.md §2.1：
    entry_hash = "sha256:" + sha256(canonical_json(fact) + prev_hash).hexdigest()
    prev_hash 初值为创世哈希 "sha256:" + "0" * 64（首条指向创世哈希）。

链上每条记录是一个 dict：{"seq": int, "entry_hash": str, "prev_hash": str, "fact": dict}。
seq 为 1-based 序号；每条算完 entry_hash 后作为下一条的 prev_hash。
"""

import hashlib

try:
    from .canonical import canonical_json  # 作为包模块导入时
except ImportError:  # 直接以脚本方式运行（verify.py 平级导入）时
    from canonical import canonical_json

__all__ = ["GENESIS_HASH", "entry_hash_of", "build_chain", "verify_chain"]

# 创世哈希：链首 prev_hash 固定值
GENESIS_HASH = "sha256:" + "0" * 64


def entry_hash_of(fact, prev_hash: str) -> str:
    """计算单条记录的 entry_hash = "sha256:" + sha256(V || prev_hash)。"""
    payload = (canonical_json(fact) + prev_hash).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def build_chain(facts):
    """按顺序对事实列表构造哈希链，返回记录列表。

    facts: list[dict]，按传入顺序即成为链序（seq 从 1 起）。
    """
    chain = []
    prev = GENESIS_HASH
    for seq, fact in enumerate(facts, start=1):
        entry_hash = entry_hash_of(fact, prev)
        chain.append(
            {
                "seq": seq,
                "entry_hash": entry_hash,
                "prev_hash": prev,
                "fact": fact,
            }
        )
        prev = entry_hash
    return chain


def _seq_key(rec):
    """排序键：非 int 的 seq 统一沉底，逐条比对时再报 MISSING_SEQ。"""
    seq = rec.get("seq")
    return seq if isinstance(seq, int) else 10 ** 12


def verify_chain(chain):
    """校验链完整性，返回结构化结果。

    按记录 seq 升序逐条比对，遇到第一个断裂点立即返回（精确指向，不凑齐再报）：
      1. seq 不连续（缺条/跳号）        -> MISSING_SEQ，broken_seq 为缺失处的 seq
      2. prev_hash 与上一条 entry_hash
         （首条为创世哈希）不符          -> PREV_MISMATCH
      3. 重算 entry_hash 与记录值不符
         （fact 被篡改）                 -> HASH_MISMATCH

    返回：
      {"ok": bool, "broken_seq": int|None, "reason": str, "checked": int}
      checked 为校验通过（含断裂前）的记录数。
    """
    if not isinstance(chain, list):
        return {
            "ok": False,
            "broken_seq": None,
            "reason": "BAD_FORMAT",
            "checked": 0,
        }

    records = sorted(chain, key=_seq_key)
    prev = GENESIS_HASH
    expected_seq = 1
    for rec in records:
        seq = rec.get("seq")
        if seq != expected_seq:
            return {
                "ok": False,
                "broken_seq": expected_seq,
                "reason": "MISSING_SEQ",
                "checked": expected_seq - 1,
            }
        if rec.get("prev_hash") != prev:
            return {
                "ok": False,
                "broken_seq": seq,
                "reason": "PREV_MISMATCH",
                "checked": expected_seq - 1,
            }
        if entry_hash_of(rec.get("fact"), prev) != rec.get("entry_hash"):
            return {
                "ok": False,
                "broken_seq": seq,
                "reason": "HASH_MISMATCH",
                "checked": expected_seq - 1,
            }
        prev = rec["entry_hash"]
        expected_seq += 1

    return {
        "ok": True,
        "broken_seq": None,
        "reason": "OK",
        "checked": len(records),
    }
