"""Agent Card 生成（A2A v1.0 `/.well-known/agent-card.json`）。

卡是**对外声明**，所以只写能兑现的东西：
  * `skills` 只列本适配器真有的三件事（查事实 / 读收口 / 查花名册），不列"能力母版"全集；
  * `capabilities.streaming=false`、`pushNotifications=false`——没有就不说有；
  * 治理口径（三态、四类、2000 字符、L0/L1 零暴露）写进 `extensions`，
    让消费方拿到卡就知道怎么读数据，而不是去猜。
"""
from __future__ import annotations

from . import __version__
from .mapping import SOURCE_ENUM, STATUS_ENUM, VALUE_MAX_CHARS

DEFAULT_URL = "http://127.0.0.1:8762/a2a"
DEFAULT_NAME = "COMA 共享记忆（只读）"

SKILLS = (
    {
        "id": "memory_query",
        "name": "查共享事实",
        "description": "按关键字检索 L2/L3 事实，返回 key / status / agent / ts 摘要；只读。",
        "tags": ["memory", "read-only", "coma-facts"],
        "examples": ["查 令牌 分发 现状", "查 同文 映射"],
        "inputModes": ["text/plain"],
        "outputModes": ["application/json"],
    },
    {
        "id": "closure_recap",
        "name": "读线程收口",
        "description": "按 contextId 取线程收口四要素（定论 / 已定未定 / 证据指针 / 生效范围），"
                       "给新接手者一个 O(1) 的开工起点。",
        "tags": ["closure", "handoff", "coma-facts"],
        "examples": ["读 ctx:DT-WB-01~LT-QW-01 的收口"],
        "inputModes": ["text/plain"],
        "outputModes": ["application/json"],
    },
    {
        "id": "roster_lookup",
        "name": "查花名册",
        "description": "按工号聚合的活跃视图，用于确认收件方 / 发件方身份存在（治理 §3）。",
        "tags": ["roster", "routing"],
        "examples": ["列花名册"],
        "inputModes": ["text/plain"],
        "outputModes": ["application/json"],
    },
)

EXTENSIONS = (
    {
        "uri": "urn:coma:facts:v1",
        "description": "coma-facts 治理口径：三态可信度、四类来源、2000 字符上限、L0/L1 零暴露。",
        "required": False,
        "params": {
            "statusEnum": list(STATUS_ENUM),
            "sourceEnum": list(SOURCE_ENUM),
            "valueMaxChars": VALUE_MAX_CHARS,
            "layerPolicy": "L0/L1 不进共享库与派生视图，适配器不返回、不计数进任务",
            "authorStamp": "agent 由服务端按凭据强制盖章；本卡不信任客户端自报",
        },
    },
)


def agent_card(store, url: str = DEFAULT_URL, name: str = DEFAULT_NAME) -> dict:
    summary = store.summary()
    return {
        "name": name,
        "description": (
            "把 coma-facts 共享事实库以 A2A 只读方式暴露：查事实、读线程收口、查花名册。"
            "不含写入通道——外部派活等于写库，需单独授权。"
        ),
        "url": url,
        "version": __version__,
        "protocolVersion": "1.0",
        "preferredTransport": "JSONRPC",
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        },
        "defaultInputModes": ["text/plain", "application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [dict(s) for s in SKILLS],
        "securitySchemes": {
            "bearer": {
                "type": "http",
                "scheme": "bearer",
                "description": "每 Agent 一枚独立令牌，服务端反查工号并强制盖章（A 层）。",
            }
        },
        "security": [{"bearer": []}],
        "extensions": [dict(e) for e in EXTENSIONS],
        "metadata": {
            "coma.visibleFacts": summary["count"],
            "coma.agents": summary["agents"],
            "coma.excludedL0L1": summary["excluded_l0_l1"],
            "coma.readOnly": True,
        },
    }
