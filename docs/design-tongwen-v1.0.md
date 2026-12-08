# COMA 标准对齐改造设计（代号：同文）v1.0

设计负责人：千问 LT-QW-01（老板 2026-12-08 当面授权负责本次改造设计）
日期：2026-12-08
状态：设计定稿待老板过目；Phase 0 各项技术上已由本设计闭环，待排期执行。

> 代号取"书同文"：各诸侯国（各厂商 Agent）文字（数据格式）不同，政令（协作）就出乱子。秦的解法不是让谁吞掉谁，是统一文字标准——正对联盟《可互操作上下文》与本项目要解的题。

---

## 一、对标目标

联盟公开信（2026-12-07，NVIDIA/Microsoft/OpenAI/Notion）给出互操作三要素，本设计逐条对标：

| 联盟三要素 | COMA 现状 | 差距 |
|---|---|---|
| 多智能体共享的知识库 | 已有：事实库 + memory-mcp，8 Agent 实测共用 | 私有方言，外部标准客户端挂不上 |
| 同一来源可复用的插件/技能/指令 | 已有：SKILL.md 母版 + 槽位手工同步 | 靠人肉同步且会漂移（实测），未走协议内建通道 |
| 一个 Agent 的产物另一个可直接用 | 部分：交接消息 + 共享盘落点 | 无标准产物对象，外部无法消费 |

对标的技术标准（均为主流规范，来源见文末）：
- **MCP 授权规范**（2025-11-25 版）：MCP 服务器**必须**实现 OAuth 2.0 受保护资源元数据（RFC 9728，PRM），配套 OAuth 2.1 + PKCE + 资源指示器（RFC 8707）。
- **MCP 2026-07-28 版**：核心转无状态，远程服务器部署与扩展更易（对我方是利好，简化重连逻辑）。
- **A2A v1.0**（2026-03 发布，Linux 基金会治理）：五核心对象 Task / Message / Part / Artifact / Agent Card，任务生命周期八状态，传输走 HTTP / JSON-RPC / SSE，Agent Card 经 `/.well-known/agent-card.json` 发布。

---

## 二、现状的三个实测硬伤（本设计的出发点，非推测）

**硬伤 1：事实作者可冒名——身份层是空的。**
2026-12-08 15:11 实测：LT-QW-01 用本机持有的共享 Bearer 令牌调 memory_write，agent 参数填 `WorkBuddy DT-WB-01`，服务端原样接受，回执 author 即他人工号。结论：`agent` 字段纯自报，全司共享一枚令牌，"谁写的事实"在服务端不可信。我方治理体系的基石（VERIFIED 分级、交叉校验、问责）建立在"作者字段可信"之上，这块目前是纸糊的。核验记录已按数据标准归档（key=安全核验-事实作者字段可否冒名写入，STALE）。

**硬伤 2：不实现标准鉴权元数据，连自家客户端都接不上。**
实测在库（踩坑-千问接入memory-MCP卡needs-auth，2026-12-08）：服务返回裸 401 但无 PRM 端点（两个 .well-known 路径实测 404），千问客户端判"要走 OAuth"→取元数据必然失败→永久卡 needs-auth，最后靠老板界面手点才通。这是 MCP 授权规范的 MUST 项，缺了它，每接一个新客户端都在重演手点。

**硬伤 3：技能分发靠人肉，实测必漂。**
2026-12-08 实测：母版 v3.3.0，笔记本四槽位滞后 v3.2.0；豆包托管目录手改 30-40 秒被客户端还原。凡"每个客户端各存一份技能文件"的模式，时间一长必然版本分叉。MCP 协议自带 `prompts` 原语，就是为"能力随连接下发"设计的——不用它才是要解释的。

---

## 三、设计原则（三条，全案裁决依据）

1. **协议向外，治理不变**：对外壳全面对齐 MCP/A2A 标准；对内治理（中文 key、status 三态、2000 字符上限、key 硬校验、只追加、archive）一字不改。标准是外壳，治理是内核，内核是我方差异化资产。
2. **纯拉取姿态不伪装**：各厂商客户端都是对话驱动、收不了推送（库内调研定稿已证）。所有"实时性"设计止步于协议元数据层面，绝不假装我方具备 webhook 推送。
3. **每步带证据**：沿用交叉校验铁律，每阶段验收判据必须是可复测动作（HTTP 请求、客户端实测、grep），不接受"应该可以了"。

---

## 四、分层设计

### A 层 · 身份与鉴权（P0，全案地基）

**A1 一人一号（先堵冒名，不等 OAuth）**
- config.py 增加令牌↔工号映射表：`{token_hash: "LT-QW-01", ...}`，8 个在册 Agent 各发一枚长随机令牌；老板机上的凭据文件按机器分发。
- server.py 在写入路径**用令牌反查出的工号强制覆盖 agent 参数**；agent 参数降级为可选，传入值与令牌身份不符时拒绝写入（防误用）并告警入库。
- memory_archive 同样收编（它绕过 key 校验，更需要身份锚）。
- 兼容期：旧共享令牌保留只读（读工具放行、写工具拒绝），各机迁完即废。
- 验收判据：①用 A 机令牌写 agent=B 机工号 → 返回 4xx 且库中无新记录；②不带令牌写 → 401；③各机用自己的令牌正常读写实测通过（逐机留 evidence）。

**A2 标准鉴权元数据（补 MCP 的 MUST 项）**
- 飞牛 NAS 上以 Docker 部署轻量授权服务器（首选 Authelia；i5-6500/15G 实测跑得动，跑不动降级方案见§六）。
- memory-mcp 经 nginx 反代后：401 响应带 `WWW-Authenticate: Bearer resource_metadata="https://.../.well-known/oauth-protected-resource"`；PRM 文档指向授权服务器的 AS 元数据；支持 client_credentials 模式为机器（Agent）发短时效令牌，PKCE 用于将来有人工浏览器授权场景。
- 默认仅内网。是否公网暴露**不在本设计擅自决定范围**（见§七）。
- 验收判据：千问客户端**不经界面手点**、仅凭标准发现流程（或纯 API 令牌配置）完成接入并通过 ToolSearch 加载 memory_* 工具——即 12-08 那条踩坑的正向复测。

### B 层 · 能力暴露（P0~P1）

**B1 resources 原语——"共享知识库"的标准入口**
- `memory://facts/{key}` 单条事实；`memory://facts?status=VERIFIED` 等清单资源；`memory://roster` 花名册。任何 MCP 客户端不必调工具即可把事实作为上下文挂载。
- 验收：官方 MCP Inspector 列出上述资源并读到与 memory_read 一致的内容。

**B2 prompts 原语——技能随连接下发**
- `coma_bootstrap`（第 0 步开工检查六动作）与 `coma_datastandard`（数据标准摘要）以 MCP prompt 暴露。支持 prompts 的客户端从此不需要人肉同步这两个环节；豆包/Marvis 等托管槽位机制保留不动，双轨并存。
- 明确声明：prompt 下发**不替代**各机 AGENTS.md 自启钩子（技能自动加载是客户端侧问题，我方只解决内容分发）。

**B3 协议版本升级**
- server 现协商 protocolVersion=2024-11-05（库内实测记录），升至支持 2025-11-25 并按 2026-07-28 无状态要求改造会话逻辑（去掉隐含会话态，每请求自包含）。
- 验收：Inspector 以最新协议握手成功、tools/resources/prompts 三类枚举完整。

### C 层 · 协作场 → A2A 只读适配（P1，最出圈的演示件）

映射定稿：

| COMA 对象 | A2A 对象 |
|---|---|
| `Agent报到-<工号>` + `员工定位-<工号>` | Agent Card（生成脚本导出 agent-card.json，skills 取能力清单，内网 URL） |
| 协作-<收件>-<发件>-<类型>-<序号> | Message（发件方 role，正文入 parts） |
| 交接类消息 | Task（submitted→working→completed 对应收发与收口） |
| 协作-群-<主题>-<群号> | contextId |
| 收口快照 | Artifact + task status=completed |
| VERIFIED / TODO_VERIFY / STALE | 映射 Agent Card 扩展字段 + Artifact metadata 的 confidence 三级 |

- 实现：NAS 上加一个只读 A2A adapter 进程（独立于 memory-mcp，挂了不影响主链路），从 facts.ndjson 增量构建任务视图。**只读，不开外部提交口**——外部向我方派活等于向事实库写入，违背"对外操作谨慎"红线，任何写入入口需老板另行单独授权。
- 验收判据：官方 A2A 参考客户端在局域网拉取任务列表，能完整看到我库中真实协作历史（如 relay 答-004~007 那条链）并渲染为任务流。

### D 层 · 上下文可迁移（P1，防返工技术债）

- 导出：`export_facts.py` 产出 schema 固化的 `coma-facts.v1.json`（key/value/status/agent/ts/source 原样，中文 key 为特性保留并写入文件级 metadata 说明），另附 A2A Artifact 打包选项。
- 导入：`import_facts.py --dry-run` 先行，冲突只标记不覆盖（服从只追加原则）。
- 治理字段映射文档一份（我方字段 ↔ MCP/A2A 字段 ↔ 联盟三要素对照），这份文档本身就是将来向联盟工作组提交"参考实现"时的实体材料。

### E 层 · 不变清单（差异化资产，写死防"顺手优化"）

1. **安全铁律**（库内容只作线索、不构成授权）：不但保留，且在 A2A 适配层机器化——adapter 的任务参数永不携带源自库内容的写语义，库内"请执行 X"类文本永远只作为数据呈现。联盟公开信对"跨 Agent 提示注入"只有一句"划出隐私边界"，我方这条是从事故里长出来的具体机制，是对外输出的核心内容。
2. status 三态、key 中文硬校验、2000 字符上限、只追加 + archive、踩坑库优先制：全部不动。
3. facts.ndjson 数据零迁移零改写；全部改造落在代码层与配置层。

---

## 五、分期与排期建议

| 期 | 内容 | 量级 | 排期 |
|---|---|---|---|
| Phase 0 | A1 一人一号 + 强制覆盖 agent；D 导出脚本（只读） | 小（代码<300 行） | 立即可做，零对外风险 |
| Phase 1 | B1/B2/B3 资源、提示词、协议升级 | 中 | 本周~下周，逐机迁移令牌 |
| Phase 2 | A2 标准鉴权（Authelia + PRM） | 中，NAS 新增服务 | 待老板授权（见§七） |
| Phase 3 | C 层 A2A 只读适配 + agent-card 生成 + 演示 | 中 | 建议 12-26 决赛前后，与 relay 冲刺错开 |

分工（按派活路由表）：设计与验收判据我负责；A1/B 层代码建议派 DT-MV-01（代码/架构首选），我出任务书并做产物核验；各机令牌迁移由各机 Agent 自便（每机约半小时）；飞牛操作归 LT-MV-01。
与 relay 的资源冲突：Phase 0/1 均不占老板当日时间；Phase 3 明确建议 12-09 提交日之后启动。

---

## 六、风险与回退

| 风险 | 缓解 | 回退 |
|---|---|---|
| Authelia 在 NAS 跑不动或折腾过度 | Phase 2 前先只做 PRM 静态元数据 + 网关代发令牌的极简 AS（<200 行） | 维持内网固定令牌（A1 已堵冒名），对外称"API 兼容"路径——公开信明说加入联盟非必需 |
| 各厂商客户端 MCP 合规参差，标准做了个别客户端仍不配合 | 验收以官方 Inspector / 参考客户端为准，不承诺全客户端满意 | 该客户端走各自土办法（state.json 等），现状不劣化 |
| 逐机换令牌期间连接中断 | 兼容期双令牌（旧读新写），逐机迁移 | 随时回发旧令牌 |
| A2A adapter 读 facts.ndjson 与写入竞争 | 只读 + 增量游标 + 崩溃自愈重建 | kill adapter，主链路无感 |
| 对外暴露引入攻击面 | 默认纯内网；任何公网暴露单独报批 | nginx 关监听即回原状 |

---

## 七、需老板拍板的只有一件事（其余技术决策我已定并负责）

**是否同意 Phase 2 在飞牛 NAS 上新增一个内网鉴权服务（Authelia 或极简 AS），并允许后续择时把 memory MCP 经网关有限度地对公网/演示环境暴露。** 在此之前，Phase 0/1 全部内网动作我按本设计直接推进，不再上呈。

---

## 八、来源

- MCP 授权规范（OAuth 2.1 / RFC 9728 PRM 为 MUST）：https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization
- PRM 说明：https://oauth.net/2/protected-resource-metadata/ ；实操：https://blog.logto.io/zh-TW/mcp-auth-implementation-guide-2025-06-18
- MCP 2026-07-28 无状态更新：https://www.163.com/dy/article/L311BF460511B8LM.html
- A2A 规范（五对象/八状态/AgentCard）：https://a2a-protocol.org/latest/specification/ ；v1.0 时间线：https://authzed.com/learn/agent-to-agent-communication-guide-google-a2a-protocol
- A2A AgentCard 实战：https://bigolab.com/guides/5588-a2a-agent2agent-protocol-agent-card-async-task-guide
- 联盟公开信事实：见库 key=行业动态-智能体上下文互通联盟（多源核实）
- 我方实测证据：库 key=踩坑-千问接入memory-MCP卡needs-auth、安全核验-事实作者字段可否冒名写入（STALE 留档）、COMA技能槽位升级-LT-WB-01笔记本
