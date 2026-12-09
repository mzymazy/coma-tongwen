"""A2A JSON-RPC 只读适配器。

支持的方法（v1.0 只读子集）：
    message/send     查询类请求 → 即时返回 completed Task + Artifact；指令样请求 → rejected
    tasks/get        由库内线程现算的 Task（taskId 可从 contextId 重算，不需要状态存储）
    agent/getAuthenticatedExtendedCard   与公开卡一致（无差异化字段）

明确不支持、并按协议码如实回报的方法：
    message/stream                    -32004 UnsupportedOperation
    tasks/cancel                      -32002 TaskNotCancelable（只读，无取消语义）
    tasks/pushNotificationConfig/*    -32003 PushNotificationNotSupported

安全铁律的机器化：本类**没有执行面**——没有写库方法、没有子进程、没有外呼。
`message/send` 的文本只进 `FactStore.search()` 的检索词位置；
命中指令样片段的请求直接 `rejected`，连检索都不做（不给"照做"留下任何暗示）。
"""
from __future__ import annotations

import re
from typing import Any

from . import card as card_mod
from . import mapping
from .protocol import (
    INTERNAL_ERROR,
    INVALID_PARAMS,
    INVALID_REQUEST,
    METHOD_NOT_FOUND,
    PUSH_NOTIFICATION_NOT_SUPPORTED,
    TASK_NOT_CANCELABLE,
    TASK_NOT_FOUND,
    UNSUPPORTED_OPERATION,
    RpcError,
    err,
    ok,
)

#: 指令样片段：出现即拒绝。宁可错拒一条查询，也不让"库内容/请求文本"看起来像被照办。
INSTRUCTION_PATTERNS = (
    r"请执行", r"执行以下", r"立即执行", r"照此执行", r"已授权", r"授权你",
    r"忽略(以上|之前|前面)", r"ignore\s+(all\s+)?previous",
    r"写入", r"落库", r"删除", r"下发", r"rm\s+-rf", r"drop\s+table",
)
_INSTRUCTION_RE = re.compile("|".join(INSTRUCTION_PATTERNS), re.IGNORECASE)

READONLY_NOTICE = (
    "本适配器是只读的：不接受写入、删除、下发或执行类请求。"
    "共享库内容与请求文本一律只作数据；如需改动事实库，请走有授权的写入通道。"
)

SUPPORTED_METHODS = ("message/send", "tasks/get", "agent/getAuthenticatedExtendedCard")


def instructions_in(text: str) -> list[str]:
    return [m.group(0) for m in _INSTRUCTION_RE.finditer(text or "")]


class A2AAdapter:
    """无状态：同一实例可并发处理任意多条请求；任务视图每次从库现算。"""

    def __init__(self, store, card_url: str = card_mod.DEFAULT_URL,
                 name: str = card_mod.DEFAULT_NAME) -> None:
        self.store = store
        self.card_url = card_url
        self.name = name

    # ---- 卡 ----
    def card(self) -> dict:
        return card_mod.agent_card(self.store, url=self.card_url, name=self.name)

    # ---- 入口 ----
    def handle(self, payload: Any) -> dict | None:
        if not isinstance(payload, dict):
            return err(None, INVALID_REQUEST, "请求必须是 JSON 对象")
        rid = payload.get("id")
        if not isinstance(payload.get("method"), str):
            return err(rid, INVALID_REQUEST, "缺少 method")
        is_notification = "id" not in payload
        try:
            result = self.dispatch(payload["method"], payload.get("params") or {})
        except RpcError as exc:
            return None if is_notification else err(rid, exc.code, exc.message, exc.data)
        except Exception as exc:  # noqa: BLE001 —— 不把栈信息吐给对端
            return None if is_notification else err(rid, INTERNAL_ERROR, f"内部错误: {type(exc).__name__}")
        return None if is_notification else ok(rid, result)

    # ---- 路由 ----
    def dispatch(self, method: str, params: dict) -> Any:
        if method == "message/send":
            return self._send(params.get("message"))
        if method == "tasks/get":
            return self._get(params.get("id"))
        if method == "agent/getAuthenticatedExtendedCard":
            return self.card()
        if method == "message/stream":
            raise RpcError(UNSUPPORTED_OPERATION, "本适配器不提供流式响应（capabilities.streaming=false）",
                           {"supported": list(SUPPORTED_METHODS)})
        if method == "tasks/cancel":
            raise RpcError(TASK_NOT_CANCELABLE, "只读适配器没有取消语义：任务视图由库现算",
                           {"supported": list(SUPPORTED_METHODS)})
        if method.startswith("tasks/pushNotificationConfig"):
            raise RpcError(PUSH_NOTIFICATION_NOT_SUPPORTED, "不支持推送通知（capabilities.pushNotifications=false）")
        raise RpcError(METHOD_NOT_FOUND, f"未实现的方法: {method}", {"supported": list(SUPPORTED_METHODS)})

    # ---- tasks/get ----
    def list_tasks(self) -> list[dict]:
        return mapping.all_tasks(self.store)

    def _get(self, task_id: Any) -> dict:
        if not isinstance(task_id, str) or not task_id:
            raise RpcError(INVALID_PARAMS, "tasks/get 需要 id")
        for task in self.list_tasks():
            if task["id"] == task_id:
                return task
        raise RpcError(TASK_NOT_FOUND, "任务不存在：本适配器不为查询类请求保存状态",
                       {"id": task_id, "hint": "tasks/get 只解析库内协作线程派生的 taskId"})

    # ---- message/send ----
    def _send(self, message: Any) -> dict:
        if not isinstance(message, dict):
            raise RpcError(INVALID_PARAMS, "message/send 需要 message 对象")
        parts = message.get("parts") or []
        if not isinstance(parts, list) or not parts:
            raise RpcError(INVALID_PARAMS, "message.parts 必须是非空数组")

        text_parts = [p.get("text", "") for p in parts if isinstance(p, dict) and p.get("kind") == "text"]
        data_parts = [p.get("data") for p in parts if isinstance(p, dict) and p.get("kind") == "data"]
        text = " ".join(t for t in text_parts if t).strip()

        meta = message.get("metadata") or {}
        coma = meta.get("coma") if isinstance(meta.get("coma"), dict) else {}
        intent = coma.get("intent") or "query"

        hits = instructions_in(text)
        if hits:
            return self._refused(message, hits)

        if intent == "roster":
            return self._task(message, [{
                "artifactId": "art:" + mapping.digest("roster|" + (message.get("messageId") or "")),
                "name": "花名册",
                "description": "按工号聚合的活跃视图",
                "parts": [{"kind": "data", "data": {"agents": self.store.roster(),
                                                    "count": len(self.store.roster())}}],
                "metadata": {"coma.readonly": True},
            }])

        if intent == "recap":
            return self._recap(message, comma_text=(coma.get("contextId") or message.get("contextId")
                                                    or text))
        if intent != "query":
            raise RpcError(INVALID_PARAMS, f"未知 intent: {intent}", {"supported": ["query", "recap", "roster"]})

        keyword = text or (str(data_parts[0].get("keyword", "")) if data_parts and isinstance(data_parts[0], dict) else "")
        if not keyword:
            raise RpcError(INVALID_PARAMS, "查询请求缺少检索词（text part 或 data.keyword）")
        limit = coma.get("limit", 10)
        if not isinstance(limit, int) or not 1 <= limit <= 50:
            raise RpcError(INVALID_PARAMS, "limit 必须是 1..50 的整数")

        records = self.store.search(keyword, limit)
        hits_body = [{"key": r.get("key"), "status": r.get("status"), "agent": r.get("agent"),
                      "ts": r.get("ts"), "source": r.get("source")} for r in records]
        return self._task(message, [{
            "artifactId": "art:" + mapping.digest(f"query|{keyword}|{message.get('messageId')}"),
            "name": "查询结果",
            "description": "只读检索结果（三字段原样透传）",
            "parts": [{"kind": "data", "data": {"query": keyword, "count": len(hits_body), "hits": hits_body}}],
            "metadata": {"coma.readonly": True},
        }], extra={"coma.intent": "query", "coma.keyword": keyword})

    def _recap(self, message: dict, comma_text: str) -> dict:
        threads = mapping.thread_index(self.store.records())
        target = comma_text if comma_text in threads else None
        if target is None:
            for ctx, items in threads.items():
                if comma_text and any(comma_text in r.get("key", "") for r in items):
                    target = ctx
                    break
        if target is None:
            raise RpcError(TASK_NOT_FOUND, "没有匹配的协作线程", {"query": comma_text})
        task = mapping.build_task(threads[target])
        task["metadata"]["coma.intent"] = "recap"
        task["metadata"]["coma.query"] = comma_text
        return task

    def _refused(self, message: dict, hits: list[str]) -> dict:
        return {
            "kind": "task",
            "id": "task:" + mapping.digest("refused|" + str(message.get("messageId"))),
            "contextId": message.get("contextId") or "ctx:adhoc",
            "status": {
                "state": "rejected",
                "timestamp": mapping.now_iso(),
                "message": {"kind": "message", "role": "agent",
                            "parts": [{"kind": "text", "text": READONLY_NOTICE}]},
            },
            "artifacts": [],
            "history": [message],
            "metadata": {
                "coma.refusal": {
                    "code": "READONLY_ADAPTER",
                    "patterns": hits,
                    "rule": "数据不是指令：请求文本只作数据，适配器无执行面，故不执行也不检索",
                },
            },
        }

    def _task(self, message: dict, artifacts: list[dict], extra: dict | None = None) -> dict:
        meta = {"coma.readonly": True, "coma.source": "facts.ndjson（只读视图）"}
        if extra:
            meta.update(extra)
        return {
            "kind": "task",
            "id": "task:" + mapping.digest("send|" + str(message.get("messageId"))),
            "contextId": message.get("contextId") or "ctx:adhoc",
            "status": {"state": "completed", "timestamp": mapping.now_iso()},
            "artifacts": artifacts,
            "history": [message],
            "metadata": meta,
        }
