"""coma-mcp —— coma-facts 的 MCP 参考服务端（B1 resources / B2 prompts / B3 协议）。

定位（必须说清，防止被当成生产服务）：
    本包是**规范的参考实现**，把"事实库能被 MCP 客户端消费"做成可跑、可判卷的东西。
    它不替代生产 COMA 服务（memory-mcp），不接生产库，不暴露写路径（写与鉴权归 A 层）。

设计约束（与仓库既有纪律一致）：
    * 纯标准库：不依赖 mcp-sdk，任何环境可复现；
    * 只读：只暴露 resources / prompts / 只读工具的读取语义；
    * 无会话态：B3 要求每请求自包含，服务端不保存会话；
    * L0/L1 零暴露：layer 标记为 L0/L1 的记录不进索引、不可读。
"""
from __future__ import annotations

__all__ = ["VERSION"]

VERSION = "0.5.0"
