# 同文 TongWen — 多 Agent 共享记忆的上下文互操作标准

> 书同文，车同轨。各厂商 Agent 说的"方言"不同，协作就出乱子。解法不是谁吞掉谁，是统一文字标准。

**同文**是 [COMA（Chief Outside Mind Agent 共享记忆中枢）](#) 项目对 2026-12-07 NVIDIA / Microsoft / OpenAI / Notion《可互操作上下文》公开信的直接回应：一套**已投入真实生产**的多 Agent 共享记忆实践，加上对其数据格式与治理规则的开放规范。

## 为什么是我们

联盟公开信把"多 Agent 共享上下文"定成了行业标准方向。但标准易得、**治理难求**——VentureBeat 评腾讯 Team Memory 开源时点破:"还没有'错了怎么办'的治理"。同文贡献的正是踩了两个月坑之后沉淀的治理内核：

| 联盟三要素 | 同文回应 |
|---|---|
| 多智能体共享知识库 | `coma-facts.v1` 事实格式规范（specs/），8 个异构 Agent 生产实测 |
| 同源可复用的技能/指令 | SKILL.md 母版 + 版本哈希校验同步机制（docs/） |
| 一个 Agent 产物另一个可直接用 | 标准导出格式 + A2A Task/Message/Artifact 只读映射（docs/） |

## 仓库结构

```
README.md                     本文件
LICENSE                       许可（文档 CC-BY-4.0；代码许可另行宣布）
specs/
  coma-facts-v1.md            事实数据格式规范 v0.1（冻结候选）
docs/
  governance.md               记忆治理方法论：状态三态、防冒名、防污染、交叉校验
  design-tongwen-v1.0.md      标准对齐改造设计全文（MCP PRM / A2A 适配 / 导出）
```

## 当前状态

- **v0.1（2026-12-08）**：设计定稿 + 格式规范首版冻结候选。本仓库为公开占位首发，先于联盟标准文档成熟期立锚点。
- 规范采用"先冻结、后广播"路线：格式细节以 `specs/coma-facts-v1.md` 为唯一事实源，任何变更走版本化修订，不做静默漂移。

## 许可

文档与规范采用 CC-BY-4.0；参考实现（memory-mcp）许可另行宣布。署名：Chief Outside Mind / COMA 团队。
