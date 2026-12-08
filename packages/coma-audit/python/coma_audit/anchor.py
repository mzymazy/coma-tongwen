# -*- coding: utf-8 -*-
"""日封口 Merkle 根 + 锚点登记与断网复算 —— TW-SEC-002 W3 离线原型。

对应设计稿 audit-trail-design-v0.1.md §2.1 / §6 W3：
  day_root = MerkleRoot(当日全部 entry_hash)
  锚定用公开透明日志/公开链锚，但**离线可用**：验证只比对锚点摘要，
  不依赖在线服务，内网部署完全离线可用。

本原型定义（写进验收，不伪装成真实 CT log 提交）：
- Merkle 树：叶子为 entry_hash 字符串；奇数节点复制最后一个补足二叉；
  层内两两 sha256(canonical_json([left,right])) 的 UTF-8 字节，上一层前缀 "sha256:"。
  单叶即自身；空集返回 "sha256:" + "0"*64（创世）。
- 锚点摘要 anchor_digest = sha256(canonical_json({
    "day": day, "root": day_root, "anchor_url": anchor_url,
    "anchored_at": anchored_at})) 的 "sha256:" + hex。
  验证方只需 {day, day_root 复算输入, anchor_url, anchored_at, anchor_digest}
  即可离线复算比对，不访问生产库、不访问在线服务。

诚实边界（§3 non-goals）：
- 本原型**不实际向 CT log 提交**；anchor_url 为登记占位（如 mock://），
  真实公开锚接入是后续项。离线验证证明的是"锚点摘要与复算 day_root 一致"，
  不证明"锚点确已对外公示"——后者依赖真实 CT log 接入。
- 锚定频率是参数：无锚时段存在被整段重造的理论可能，安全边界由频率决定。
"""
import hashlib

try:
    from .canonical import canonical_json
except ImportError:
    from canonical import canonical_json

__all__ = ["GENESIS", "merkle_root", "anchor_digest", "build_anchor", "verify_anchor"]

GENESIS = "sha256:" + "0" * 64


def _h(node: str) -> str:
    return "sha256:" + hashlib.sha256(
        canonical_json(node).encode("utf-8")).hexdigest()


def merkle_root(entry_hashes: list) -> str:
    """对 entry_hash 字符串列表算 Merkle 根；奇数节点复制末位补足二叉。"""
    if not entry_hashes:
        return GENESIS
    layer = list(entry_hashes)
    while len(layer) > 1:
        if len(layer) % 2:
            layer = layer + [layer[-1]]
        nxt = []
        for i in range(0, len(layer), 2):
            pair = canonical_json([layer[i], layer[i + 1]])
            nxt.append("sha256:" + hashlib.sha256(pair.encode("utf-8")).hexdigest())
        layer = nxt
    return layer[0]


def anchor_digest(*, day: str, root: str, anchor_url: str, anchored_at: str) -> str:
    """锚点摘要：把锚点四要素 canonical JSON 后 sha256。"""
    payload = canonical_json({
        "day": day, "root": root,
        "anchor_url": anchor_url, "anchored_at": anchored_at,
    })
    return "sha256:" + hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_anchor(*, day: str, entry_hashes: list, anchor_url: str,
                 anchored_at: str) -> dict:
    """登记一个日锚点。返回 {day, root, entry_count, anchor_url, anchored_at, anchor_digest}。"""
    root = merkle_root(entry_hashes)
    return {
        "day": day,
        "root": root,
        "entry_count": len(entry_hashes),
        "anchor_url": anchor_url,
        "anchored_at": anchored_at,
        "anchor_digest": anchor_digest(
            day=day, root=root, anchor_url=anchor_url, anchored_at=anchored_at),
    }


def verify_anchor(anchor: dict, entry_hashes: list) -> dict:
    """断网复算：用传入的 entry_hashes 重算 day_root 与 anchor_digest 并比对。

    entry_hashes 来自另一台机器上的链文件（不经生产库），全程无网络。
    返回 {"ok": bool, "reason": str}
    """
    if not isinstance(anchor, dict):
        return {"ok": False, "reason": "BAD_FORMAT"}
    for k in ("day", "root", "anchor_url", "anchored_at", "anchor_digest"):
        if k not in anchor:
            return {"ok": False, "reason": "MISSING_" + k}
    recomputed_root = merkle_root(entry_hashes)
    if recomputed_root != anchor["root"]:
        return {"ok": False, "reason": "ROOT_MISMATCH",
                "recomputed": recomputed_root}
    recomputed_digest = anchor_digest(
        day=anchor["day"], root=anchor["root"],
        anchor_url=anchor["anchor_url"], anchored_at=anchor["anchored_at"])
    if recomputed_digest != anchor["anchor_digest"]:
        return {"ok": False, "reason": "DIGEST_MISMATCH",
                "recomputed": recomputed_digest}
    return {"ok": True, "reason": "OK"}
