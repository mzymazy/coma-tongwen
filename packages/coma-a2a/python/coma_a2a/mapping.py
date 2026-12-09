"""事实 ↔ A2A v1.0 对象映射（只读单向）。

方向只有一个：**库 → A2A**。反向（A2A 消息落库）在本包里不存在，
这不是"暂未实现"，而是设计选择：外部向我方派活等于向事实库写入，
任何写入口须单独授权（设计稿 C 层 P1 红线）。

三条不变量（每条都由测试盯住）：

    I1 只读      没有任何函数接收可写路径；任务视图全部由库现算，不落盘、不缓存。
    I2 无损      status / source / agent 三字段在每次转换中原样携带：
                 `Message.metadata` 带 source_class，`Artifact.metadata` 带 confidence，
                 两者都带 agent 与 ts，不做任何归一或映射表变换。
    I3 非指令    请求文本只作检索词；指令样请求由 adapter 拒绝（见 adapter.py），
                 本模块的映射函数不读任何"动作字段"。

线程模型（读侧）：
    `协作-<收件方>-<发件方>-<类型>-<序号>`（specs §4 专用格式）按参与者与主题聚成线程，
    线程 id 由参与者集合规范化得出，因此 A→B 与 B→A 的同一条线程不会裂成两条。
    taskId 由 contextId 派生并取哈希前 16 位，**可从库里重算**，不需要任务状态存储。
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta, timezone

STATUS_ENUM = ("VERIFIED", "TODO_VERIFY", "STALE")
SOURCE_ENUM = ("实测", "文档", "推测", "项目定义")
VALUE_MAX_CHARS = 2000

#: A2A v1.0 任务八状态（本适配器只产出其中 4 个，其余按表映射后如实说明）
TASK_STATES = ("submitted", "working", "input-required", "completed",
               "canceled", "failed", "rejected", "auth-required")

THREAD_TYPES = ("任务", "问", "答", "交接", "广播", "结")
CLOSING_TYPE = "结"

#: 工号形态：`<组织>-<角色>-<两位序号>`（如 DT-WB-01）。读模型靠它切分 key 中的参与者段。
AGENT_RE = re.compile(r"[A-Z]{2,}-[A-Z]{2,}-\d{2}")
COOP_KEY_RE = re.compile(r"^协作-(?P<body>.+)-(?P<mtype>" + "|".join(THREAD_TYPES) + r")-(?P<seq>\d+)$")

#: 收口四要素的文本标签（specs §3.1；字段集不变，四要素由写语义承载）
LABELS = (("conclusion", "定论"), ("settled", "已定"), ("open", "未定"),
          ("evidence", "证据指针"), ("scope", "生效范围"))
LABEL_RE = re.compile(r"(定论|已定|未定|证据指针|生效范围)\s*[：:]")
EVIDENCE_SPLIT_RE = re.compile(r"[；;。、]")

_TZ = timezone(timedelta(hours=8))


def now_iso() -> str:
    return datetime.now(_TZ).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def digest(text: str, n: int = 16) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:n]


# ---------------------------------------------------------------- key / 线程

def parse_coop_key(key: str) -> dict | None:
    """解析协作 key；非协作 key 或工号段不足两个时返回 None。

    返回 recipient（收件方）/ sender（发件方）/ mtype / seq / topic / contextId / taskId。
    key 方向是 `<收件方>-<发件方>`（specs §4），与信件语义一致：先写收件人。
    """
    if not isinstance(key, str):
        return None
    m = COOP_KEY_RE.match(key)
    if not m:
        return None
    body = m.group("body")
    agents = AGENT_RE.findall(body)
    if len(agents) < 2:
        return None
    recipient, sender = agents[0], agents[1]
    topic = AGENT_RE.sub("", body).strip("-")  # 工号之外的部分（可能为空）
    pair = "~".join(sorted((recipient, sender)))
    context_id = f"ctx:{pair}" + (f":{topic}" if topic else "")
    return {
        "recipient": recipient,
        "sender": sender,
        "mtype": m.group("mtype"),
        "seq": m.group("seq"),
        "topic": topic,
        "contextId": context_id,
        "taskId": "task:" + digest(context_id),
    }


def thread_index(records: list[dict]) -> dict[str, list[dict]]:
    """把协作消息按 contextId 聚成线程，线程内按 (ts, seq) 升序。"""
    threads: dict[str, list[dict]] = {}
    for rec in records:
        coop = parse_coop_key(rec.get("key", ""))
        if coop is None:
            continue
        threads.setdefault(coop["contextId"], []).append(rec)
    for items in threads.values():
        items.sort(key=lambda r: (r.get("ts") or "", parse_coop_key(r["key"])["seq"]))
    return threads


def closure_of(thread: list[dict]) -> dict | None:
    """线程内最后一条 `结`（只追加库以最新一条为准）。"""
    hit = None
    for rec in thread:
        if parse_coop_key(rec.get("key", ""))["mtype"] == CLOSING_TYPE:
            hit = rec
    return hit


# ---------------------------------------------------------------- 收口四要素

def split_closure(value: str) -> dict:
    """从收口正文里切出四要素（文本承载，不改字段集）。

    返回 {conclusion, open_items, evidence, scope, missing, raw}。
    四要素缺项写入 missing，供 task 状态与 lint 报告使用。
    """
    text = value or ""
    hits = list(LABEL_RE.finditer(text))
    chunks: dict[str, str] = {}
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        chunks[m.group(1)] = text[m.end():end].strip(" \n\t。；;")

    open_items: list[dict] = []
    for label in ("已定", "未定"):
        if chunks.get(label):
            open_items.append({"state": label, "text": chunks[label]})

    evidence: list[str] = []
    if chunks.get("证据指针"):
        evidence = [p.strip(" \n\t") for p in EVIDENCE_SPLIT_RE.split(chunks["证据指针"]) if p.strip(" \n\t")]

    elements = {
        "conclusion": chunks.get("定论") or None,
        "open_items": open_items,
        "evidence": evidence,
        "scope": chunks.get("生效范围") or None,
        "raw": text,
    }
    missing = [name for name in ("conclusion", "open_items", "evidence", "scope") if not elements[name]]
    elements["missing"] = missing
    return elements


def thread_state(thread: list[dict]) -> tuple[str, dict]:
    """线程 → (A2A TaskState, 判定说明)。

    映射口径与 docs/mappings-tongwen-v1.md §2.3 一致：
        无收口              → working（过程态）
        收口缺要素          → working（仍未定，不允许冒充 completed）
        收口四要素齐备      → completed
        收口已被标 STALE    → canceled（旧结论被推翻）
    """
    closure = closure_of(thread)
    if closure is None:
        return "working", {"reason": "no_closure"}
    if closure.get("status") == "STALE":
        return "canceled", {"reason": "closure_superseded"}
    elements = split_closure(closure.get("value"))
    if elements["missing"]:
        return "working", {"reason": "closure_incomplete", "missing": elements["missing"]}
    return "completed", {"reason": "closure_complete"}


# ---------------------------------------------------------------- 对象构造

def fact_to_message(rec: dict, coop: dict) -> dict:
    """一条事实 → A2A Message（data part + 三字段无损的 metadata）。"""
    return {
        "kind": "message",
        "messageId": "msg:" + digest(f"{rec.get('key')}|{rec.get('ts')}|{rec.get('value')}"),
        "role": "agent",
        "contextId": coop["contextId"],
        "taskId": coop["taskId"],
        "parts": [{
            "kind": "data",
            "data": {f: rec.get(f) for f in ("ts", "agent", "key", "value", "status", "source")},
        }],
        "metadata": {
            "coma.confidence": rec.get("status"),
            "coma.source_class": rec.get("source"),
            "coma.agent": rec.get("agent"),
            "coma.key": rec.get("key"),
            "coma.ts": rec.get("ts"),
            "coma.message_type": coop["mtype"],
        },
    }


def closure_to_artifact(rec: dict, coop: dict, elements: dict) -> dict:
    """收口事实 → A2A Artifact（四要素入 parts，另附证据指针 part）。"""
    return {
        "artifactId": "art:" + digest(f"{rec.get('key')}|{rec.get('ts')}|closure"),
        "name": rec.get("key"),
        "description": "线程收口（定论 / 已定未定 / 证据指针 / 生效范围）",
        "parts": [
            {"kind": "data", "data": {
                "closure_elements": {
                    "conclusion": elements["conclusion"],
                    "open_items": elements["open_items"],
                    "evidence": elements["evidence"],
                    "scope": elements["scope"],
                },
                "missing": elements["missing"],
            }},
            {"kind": "data", "data": {
                "evidence_pointer": {
                    "refs": elements["evidence"],
                    "closure_key": rec.get("key"),
                    "agent": rec.get("agent"),
                    "ts": rec.get("ts"),
                    "source_class": rec.get("source"),
                },
            }},
        ],
        "metadata": {
            "coma.confidence": rec.get("status"),
            "coma.source_class": rec.get("source"),
            "coma.agent": rec.get("agent"),
            "coma.attestation": None,  # 导出件签名在 coma-audit；本适配器不持有密钥
        },
    }


def build_task(thread: list[dict]) -> dict:
    """线程 → A2A Task（状态、历史消息、收口 Artifact 全部现算）。"""
    first = parse_coop_key(thread[0]["key"])
    state, why = thread_state(thread)
    closure = closure_of(thread)
    artifacts = []
    if closure is not None:
        artifacts.append(closure_to_artifact(closure, parse_coop_key(closure["key"]),
                                             split_closure(closure.get("value"))))
    last_ts = max((r.get("ts") or "" for r in thread), default=None)
    return {
        "kind": "task",
        "id": first["taskId"],
        "contextId": first["contextId"],
        "status": {"state": state, "timestamp": last_ts},
        "artifacts": artifacts,
        "history": [fact_to_message(r, parse_coop_key(r["key"])) for r in thread],
        "metadata": {
            "coma.thread_size": len(thread),
            "coma.state_reason": why["reason"],
            "coma.missing_elements": why.get("missing"),
            "coma.participants": sorted({first["recipient"], first["sender"]}),
            "coma.topic": first["topic"] or None,
        },
    }


def all_tasks(store) -> list[dict]:
    """库内全部线程的任务视图（按最后一条 ts 降序）。"""
    tasks = [build_task(items) for items in thread_index(store.records()).values()]
    tasks.sort(key=lambda t: t["status"].get("timestamp") or "", reverse=True)
    return tasks
