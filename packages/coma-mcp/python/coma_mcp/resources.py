"""B1：resources 原语——让事实成为可挂载的上下文。

暴露三个位置：
    memory://facts                 事实索引（可按 ?status=VERIFIED 过滤）
    memory://facts/{key}           单条事实（只追加库中以最新一条为准）
    memory://roster                花名册（按 agent 聚合的活跃度视图）

URI 模板单独列出（resources/templates/list），客户端据此可推导任意 key 的地址。
所有读取都是只读的；L0/L1 永远不可见（见 store.py）。
"""
from __future__ import annotations

import json
from urllib.parse import parse_qs, unquote

from .protocol import INVALID_PARAMS, RpcError
from .store import FactStore

URI_FACTS = "memory://facts"
URI_ROSTER = "memory://roster"
TEMPLATE_FACT = "memory://facts/{key}"
MIME = "application/json"

STATUS_VALUES = ("VERIFIED", "TODO_VERIFY", "STALE")


def canonical(value) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def parse_uri(uri: str) -> tuple[str, dict]:
    """把资源 URI 解析为 (kind, params)。非法 URI 抛 INVALID_PARAMS。"""
    if not isinstance(uri, str):
        raise RpcError(INVALID_PARAMS, "uri 必须是字符串")
    if uri == URI_ROSTER:
        return "roster", {}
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
    raise RpcError(INVALID_PARAMS, f"不支持的资源 URI: {uri}", {"supported": [URI_FACTS, TEMPLATE_FACT, URI_ROSTER]})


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
    if kind == "facts_index":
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
