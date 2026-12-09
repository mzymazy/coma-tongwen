"""B1/B4：resources 原语——让事实成为可挂载的上下文。

暴露四个位置：
    memory://facts                 事实索引（可按 ?status=VERIFIED 过滤）
    memory://facts/{key}           单条事实（只追加库中以最新一条为准）
    memory://roster                花名册（按 agent 聚合的活跃度视图）
    memory://export/coma-facts.v1.json   导出件（CON-EXP 同口径，确定可复算）

URI 模板单独列出（resources/templates/list），客户端据此可推导任意 key 的地址。
所有读取都是只读的；L0/L1 永远不可见（见 store.py）。
"""
from __future__ import annotations

import json
import re
from urllib.parse import parse_qs, unquote

from .protocol import INVALID_PARAMS, RpcError
from .store import FactStore

URI_FACTS = "memory://facts"
URI_ROSTER = "memory://roster"
URI_EXPORT = "memory://export/coma-facts.v1.json"
TEMPLATE_FACT = "memory://facts/{key}"
MIME = "application/json"

STATUS_VALUES = ("VERIFIED", "TODO_VERIFY", "STALE")

#: 导出件格式标识与六字段（specs/coma-facts-v1.md §7）
FORMAT_ID = "coma-facts.v1"
EXPORT_FIELDS = ("ts", "agent", "key", "value", "status", "source")
_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$")


def build_export(store: FactStore, exported_at: str | None = None,
                 producer: str = "coma-mcp (reference)") -> dict:
    """构造导出件正文（CON-EXP-01/02/03/08）。

    确定性口径：默认**不写** `exported_at`（CON-EXP-08 允许"固定或排除"），
    facts 按 (ts, key, value) 升序稳定排列，metadata 不含时间与主机信息。
    因此同一库连续两次读取逐字节一致，SHA256 可被第三方独立复算。
    调用方显式传 `?at=` 时才写入 `exported_at`，此时该字段不属于可复算部分。
    """
    facts: list[dict] = []
    skipped = 0
    for rec in store.records():
        row = {f: rec.get(f) for f in EXPORT_FIELDS}
        if any(row[f] in (None, "") for f in EXPORT_FIELDS):
            skipped += 1
            continue
        facts.append(row)
    facts.sort(key=lambda r: (r["ts"], r["key"], r["value"]))

    body: dict = {"format": FORMAT_ID}
    if exported_at:
        body["exported_at"] = exported_at
    body["producer"] = producer
    body["count"] = len(facts)
    body["metadata"] = {
        "layer_policy": "L0/L1 不进共享导出（specs §10.1 / CON-LAY）",
        "excluded_l0_l1": store.excluded_count,
        "skipped_invalid": skipped,
        "deterministic": exported_at is None,
        "key_language": "zh（中文 key 为特性保留，不是缺陷）",
        "unknown_fields": "ignored（前向兼容，specs §9）",
    }
    body["facts"] = facts
    return body


def canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def parse_uri(uri: str) -> tuple[str, dict]:
    """把资源 URI 解析为 (kind, params)。非法 URI 抛 INVALID_PARAMS。"""
    if not isinstance(uri, str):
        raise RpcError(INVALID_PARAMS, "uri 必须是字符串")
    if uri == URI_ROSTER:
        return "roster", {}
    if uri == URI_EXPORT or uri.startswith(URI_EXPORT + "?"):
        params: dict = {"at": None, "producer": None}
        if uri.startswith(URI_EXPORT + "?"):
            qs = parse_qs(uri[len(URI_EXPORT) + 1:])
            at = (qs.get("at") or [None])[0]
            if at is not None and not _ISO_RE.match(at):
                raise RpcError(INVALID_PARAMS, f"at 必须是带时区的 ISO 8601 时间，实际 {at!r}")
            params["at"] = at
            params["producer"] = (qs.get("producer") or [None])[0]
        return "export", params
    if uri == URI_FACTS:
        return "facts_index", {}
    if uri.startswith(URI_FACTS + "?"):
        qs = parse_qs(uri[len(URI_FACTS) + 1:])
        status = (qs.get("status") or [None])[0]
        if status is not None and status not in STATUS_VALUES:
            raise RpcError(INVALID_PARAMS, f"status 只能是 {STATUS_VALUES}，实际 {status!r}")
        return "facts_index", {"status": status}
    if uri.startswith(URI_FACTS + "/"):
        key = unquote(uri[len(URI_FACTS) + 1:])
        if not key:
            raise RpcError(INVALID_PARAMS, "事实 URI 缺少 key")
        return "fact", {"key": key}
    raise RpcError(INVALID_PARAMS, f"不支持的资源 URI: {uri}",
                   {"supported": [URI_FACTS, TEMPLATE_FACT, URI_ROSTER, URI_EXPORT]})


def list_resources(store: FactStore) -> list[dict]:
    s = store.summary()
    return [
        {
            "uri": URI_FACTS,
            "name": "共享事实索引",
            "description": f"L2/L3 事实索引（{s['count']} 条 / {s['keys']} 个 key），可按 ?status= 过滤",
            "mimeType": MIME,
        },
        {
            "uri": URI_ROSTER,
            "name": "花名册",
            "description": f"按工号聚合的活跃视图（{s['agents']} 个工号）",
            "mimeType": MIME,
        },
        {
            "uri": URI_EXPORT,
            "name": "导出件（coma-facts.v1）",
            "description": (
                f"按常见导出格式固化的事实快照（{s['count']} 条，ts 升序）；"
                "默认不含 exported_at，同一库两次读取逐字节一致，可独立复算 SHA256"
            ),
            "mimeType": MIME,
        },
    ]


def list_templates(store: FactStore) -> list[dict]:
    return [
        {
            "uriTemplate": TEMPLATE_FACT,
            "name": "单条事实",
            "description": "按 key 读取事实（只追加库取最新一条）；key 需 percent-encode",
            "mimeType": MIME,
        }
    ]


def read(store: FactStore, uri: str) -> dict:
    kind, params = parse_uri(uri)
    if kind == "export":
        text = canonical(build_export(store, params.get("at"),
                                      params.get("producer") or "coma-mcp (reference)"))
    elif kind == "facts_index":
        rows = store.by_status(params.get("status"))
        body = {
            "count": len(rows),
            "status_filter": params.get("status"),
            "facts": [
                {"key": r.get("key"), "status": r.get("status"), "agent": r.get("agent"), "ts": r.get("ts")}
                for r in rows
            ],
        }
        text = canonical(body)
    elif kind == "roster":
        text = canonical({"agents": store.roster(), "count": len(store.roster())})
    else:
        rec = store.latest(params["key"])
        if rec is None:
            raise RpcError(INVALID_PARAMS, f"key 不存在或不可见: {params['key']}")
        text = canonical(rec)
    return {"contents": [{"uri": uri, "mimeType": MIME, "text": text}]}
