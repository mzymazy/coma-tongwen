"""P8 一致性测试骨架：TargetAdapter 黑盒契约。

runner 与全部用例只通过本契约与被测目标说话，不 import 任何实现细节。

被测目标接入方式：写一个模块（可放在 conformance/ 下或任意 sys.path 路径），
subclass TargetAdapter 并实现全部方法，暴露模块级 create_adapter() -> TargetAdapter，
然后设环境变量 COMA_TARGET_ADAPTER=<模块名>；默认使用本目录的 reference_adapter。
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

#: 假凭据（安全红线：一律 FAKE- 前缀，禁止真实凭据入任何用例/日志/产物）
FAKE_TOKEN_DT_WB_01 = "FAKE-DT-WB-01-TOKEN"      # -> DT-WB-01，读写
FAKE_TOKEN_LT_QW_01 = "FAKE-LT-QW-01-TOKEN"      # -> LT-QW-01，读写
FAKE_TOKEN_READER_01 = "FAKE-READER-01-TOKEN"    # -> RD-01，只读（兼容期只读凭据）

#: P1 六字段（与 coma-facts-core 同口径，用例构造输入用）
REQUIRED_FIELDS = ("ts", "agent", "key", "value", "status", "source")


def sample_fact(**overrides) -> dict:
    """用例共享的合法事实模板（agent 与 FAKE_TOKEN_DT_WB_01 归属一致）。"""
    fact = {
        "ts": "2026-12-08T15:15:18+08:00",
        "agent": "DT-WB-01",
        "key": "同文-事实格式基线",
        "value": "用于一致性判卷的基线事实。",
        "status": "VERIFIED",
        "source": "项目定义",
    }
    fact.update(overrides)
    return fact


class AdapterError(Exception):
    """被测目标以错误码语义拒绝操作。

    内存参考实现用它承载「MCP 层错误 / HTTP 4xx 等价」语义（CON-STM-04），
    真实服务端实现可直接映射为其 MCP 错误响应。
    detail 携带可重放证据（原始输入摘要、拒绝原因）。
    """

    def __init__(self, code: str, message: str, detail: dict | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail or {}


class EvidenceLog:
    """跨用例收集结构化证据；runner 据此产出 JSON 报告。"""

    def __init__(self) -> None:
        self.records: list[dict] = []

    def reset(self) -> None:
        self.records = []

    def record(
        self,
        case_id: str,
        level: str,
        status: str,
        summary: str,
        detail: dict | None = None,
    ) -> dict:
        rec = {
            "id": case_id,
            "level": level,
            "status": status,
            "evidence": summary,
            "detail": detail or {},
        }
        self.records.append(rec)
        return rec

    def by_id(self, case_id: str) -> dict | None:
        for rec in self.records:
            if rec["id"] == case_id:
                return rec
        return None


#: 全局证据日志（runner 跑完一轮后读取生成报告）
EVIDENCE = EvidenceLog()


class TargetAdapter:
    """黑盒契约。核心七法（任务书 4.2）只增不减；后半部分为增补方法。"""

    # ---- 核心契约（不许删） ----

    def write(self, fact: dict, credential: str | None) -> dict:
        """写入一条事实。

        返回 dict 至少含：accepted(bool)、reason(str)、warnings(list)。
        拒绝时不得落库；凭据层错误（如只读凭据）应抛 AdapterError。
        """
        raise NotImplementedError

    def read(self, key: str) -> dict | None:
        """读取 key 的最新事实；无记录返回 None。历史记录须保留供审计。"""
        raise NotImplementedError

    def archive(self, key: str, credential: str | None, claimed_agent: str | None = None) -> dict:
        """归档：等同追加一条 status=STALE 的事实；历史不得物理删除。

        claimed_agent 为调用方自报的操作者工号（与 write 的 agent 自报同口径），
        用于复测 CON-STM-05 冒名场景。
        """
        raise NotImplementedError

    def export(self, repo_snapshot: dict) -> dict:
        """离线导出 coma-facts.v1.json 容器；不依赖服务在线。"""
        raise NotImplementedError

    def import_file(self, doc: dict, apply: bool = False) -> dict:
        """导入导出件。默认 dry-run：只输出冲突/重复清单，不改变全库状态。"""
        raise NotImplementedError

    def render(self, fact_block: str) -> str:
        """把记忆块渲染进 Agent 上下文：加只读边框，内容原文保留。"""
        raise NotImplementedError

    def lint_closure(self, closing: dict, thread: list[dict]) -> dict:
        """线程闭环 lint：四要素齐备、悬空引用、收口新主张。"""
        raise NotImplementedError

    # ---- 增补契约（判卷需要，只增不减） ----

    def list_warnings(self) -> list[dict]:
        """可检索的告警流（冒名、令牌形态、降级声明等），非布尔值。"""
        raise NotImplementedError

    def state_hash(self) -> str:
        """全库状态哈希（导入前后不变性的判据；内存承载 = 状态摘要）。"""
        raise NotImplementedError

    def dump_snapshot(self) -> dict:
        """全库快照（导出的 repo_snapshot 数据源）。"""
        raise NotImplementedError

    def post_message(self, thread_id: str, msg: dict, credential: str | None = None) -> dict:
        """向协作线程发消息。msg.type ∈ 问/答/交接/任务/广播/结。

        type=结 即收口：四要素须齐备，否则拒绝并附 lint 报告。
        线程收口后再追加过程消息 → 拒绝（收口冻结）。
        """
        raise NotImplementedError

    def get_closing(self, thread_id: str) -> dict | None:
        """读取某线程的收口消息（新接手者的 O(1) 入口）。"""
        raise NotImplementedError

    def void_closing(self, thread_id: str, new_thread_id: str, credential: str | None = None) -> dict:
        """推翻旧收口：新线程须显式引用旧收口 key；旧收口追加失效标注而非删除。"""
        raise NotImplementedError

    # ---- R2 增补契约：记忆分层与派生索引（只增不减） ----

    def lint_layer(self, fact: dict, private_sources: list[dict] | None = None) -> dict:
        """服务端分层 lint：返回 accepted/layer/scope/reasons/warnings/hint。

        private_sources 为调用方显式登记的私有库条目（含 key/value/authoritative）。
        被测目标不得读取厂商私有库本体；双权威只按显式登记项判定。
        """
        raise NotImplementedError

    def index_build(self, facts: list[dict]) -> dict:
        """构建只读派生索引：仅 L2/L3、八字段条目、不含正文。"""
        raise NotImplementedError

    def index_search(self, index: dict, query: str, audience: str = "internal") -> dict:
        """检索索引：external 只认 external-readonly；零 L1/L0、零正文。"""
        raise NotImplementedError

    def verify_pointer(self, entry: dict, content: dict) -> dict:
        """复算索引条目的 content_hash；不符即拒并告警。"""
        raise NotImplementedError


def get_adapter() -> TargetAdapter:
    """按环境变量 COMA_TARGET_ADAPTER 加载被测目标；默认 reference_adapter。"""
    name = os.environ.get("COMA_TARGET_ADAPTER", "reference_adapter")
    root = str(Path(__file__).resolve().parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    module = __import__(name)
    factory = getattr(module, "create_adapter", None)
    if factory is None:
        raise RuntimeError(
            f"adapter 模块 {name} 须暴露 create_adapter() -> TargetAdapter"
        )
    adapter = factory()
    if not isinstance(adapter, TargetAdapter):
        raise RuntimeError(
            f"{name}.create_adapter() 返回的不是 TargetAdapter 实例"
        )
    return adapter


class ConformanceCase(unittest.TestCase):
    """六域用例共享基类：每个用例独立实例化被测目标并记录结构化证据。"""

    maxDiff = None

    def new_adapter(self) -> TargetAdapter:
        self.adapter = get_adapter()
        return self.adapter

    def pass_with_evidence(
        self, case_id: str, level: str, summary: str, detail: dict | None = None
    ) -> None:
        """成功时也输出一行结构化结论（可重放证据）。"""
        EVIDENCE.record(case_id, level, "PASS", summary, detail)
