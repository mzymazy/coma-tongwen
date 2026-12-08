"""P10 派生索引（规范 §10.5）：只搬元数据与指针，不搬正文；全程只读。

- 条目恰好八字段：ts/agent/key/summary/layer/scope/locator/content_hash。
- 只登记 L2/L3；L0/L1（含 scope=personal）一律不入索引。
- content_hash = sha256(事实按 R1 §2.1.3 canonical JSON 序列化)，取回正文前复算。
- scope 二值：org-internal（默认）/ external-readonly；外部检索只认后者。
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from coma_facts_core import ValidationError, validate_fact

from .layers import classify_layer, lint_layer

FORMAT_ID = "coma-index.v1"
INDEX_FIELDS = ("ts", "agent", "key", "summary", "layer", "scope", "locator", "content_hash")
SUMMARY_MAX_CODE_POINTS = 200
_COMPACT = (",", ":")


def canonical_json_bytes(value: object) -> bytes:
    """R1 §2.1.3 canonical JSON（与 conformance/ref_impl.py 同参数、独立实现）。"""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=_COMPACT, allow_nan=False)
    return text.encode("utf-8")


def content_hash(fact: dict[str, Any]) -> str:
    """事实正文的内容哈希；覆盖传入事实的全部字段（含可选字段）。"""
    return "sha256:" + hashlib.sha256(canonical_json_bytes(fact)).hexdigest()


def _summary(value: str) -> str:
    # 码点切片：Python str 迭代天然按码点，emoji 不会被截成半个
    return "".join(list(value)[:SUMMARY_MAX_CODE_POINTS])


def build_index(facts: list[dict[str, Any]]) -> dict[str, Any]:
    """从合法 Fact 列表派生只读索引；非法事实与 L0/L1 直接跳过并计数。"""
    entries: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    for i, fact in enumerate(facts or []):
        try:
            validate_fact(fact)  # P1 六字段硬校验，可选字段按 §7 忽略规则放行
        except ValidationError as exc:
            skipped.append({"at": str(i), "reason": "invalid_fact", "detail": exc.message})
            continue
        verdict = lint_layer(fact)
        if not verdict["accepted"]:
            skipped.append({"at": str(i), "reason": "lint_rejected", "reasons": verdict["reasons"]})
            continue
        layer = verdict["layer"]
        scope = verdict["scope"]
        if layer in ("L0", "L1") or scope == "personal":
            skipped.append({"at": str(i), "reason": "layer_excluded", "layer": layer, "scope": scope})
            continue
        if scope not in ("org-internal", "external-readonly"):
            skipped.append({"at": str(i), "reason": "invalid_index_scope", "scope": scope})
            continue
        summary = _summary(str(fact.get("value", "")))
        if len(summary) > SUMMARY_MAX_CODE_POINTS:
            skipped.append({"at": str(i), "reason": "summary_too_long"})
            continue
        entries.append({
            "ts": fact["ts"],
            "agent": fact["agent"],
            "key": fact["key"],
            "summary": summary,
            "layer": layer,
            "scope": scope,
            "locator": {"kind": "shared-memory", "ref": "coma-facts"},
            "content_hash": content_hash(fact),
        })
    return {
        "format": FORMAT_ID,
        "count": len(entries),
        "entries": entries,
        "skipped": skipped,
        "note": "只读派生索引：仅元数据与指针，不含 value 正文；L0/L1 不入索引。",
    }


def search(
    index: dict[str, Any], query: str, audience: str = "internal"
) -> dict[str, Any]:
    """检索索引。audience=external 时只返回 external-readonly 条目。

    CON-LAY-04：全部 L2 命中可定位、零 L1/L0、零正文。
    CON-LAY-05：org-internal 条目对外部一律拒绝。
    """
    if audience not in ("internal", "external"):
        return {"ok": False, "reason": "INVALID_AUDIENCE", "hits": [], "denied": 0}
    q = (query or "").lower()
    hits: list[dict[str, Any]] = []
    denied = 0
    anomalies: list[str] = []
    for entry in index.get("entries", []):
        if tuple(sorted(entry.keys())) != tuple(sorted(INDEX_FIELDS)):
            anomalies.append("FIELD_SET_MISMATCH:" + str(entry.get("key", "")))
            continue
        if entry.get("layer") in ("L0", "L1") or entry.get("scope") == "personal":
            anomalies.append("LEAKED_PRIVATE_LAYER:" + str(entry.get("key", "")))
            continue
        if audit_value_present(entry):
            anomalies.append("VALUE_BODY_PRESENT:" + str(entry.get("key", "")))
            continue
        if q and q not in str(entry.get("key", "")).lower() and q not in str(entry.get("summary", "")).lower():
            continue
        if audience == "external" and entry.get("scope") != "external-readonly":
            denied += 1
            continue
        hits.append(dict(entry))
    return {
        "ok": not anomalies,
        "audience": audience,
        "hits": hits,
        "denied": denied,
        "anomalies": anomalies,
        "contains_value": False,
    }


def audit_value_present(entry: dict[str, Any]) -> bool:
    """索引条目不得携带正文（含 aliased 字段名）。"""
    forbidden = {"value", "body", "text", "content", "正文"}
    return bool(forbidden.intersection(entry.keys()))


def verify_pointer(entry: dict[str, Any], content: dict[str, Any]) -> dict[str, Any]:
    """取回正文前复算 content_hash（CON-LAY-06）。"""
    expected = str(entry.get("content_hash", ""))
    actual = content_hash(content)
    if not expected.startswith("sha256:"):
        return {"ok": False, "reason": "MALFORMED_POINTER", "expected": expected, "actual": actual}
    if expected != actual:
        return {"ok": False, "reason": "CONTENT_HASH_MISMATCH", "expected": expected, "actual": actual}
    return {"ok": True, "reason": "OK", "expected": expected, "actual": actual}
