# 同文 TongWen — 智能体互操作上下文中缺失的治理层
# TongWen — The Missing Governance Layer for Interoperable Agent Context

> 🇨🇳 中文（主推） · [English ↓](#english)

---

## 中文

> **2026-12-07，NVIDIA / Microsoft / OpenAI / Notion 联名公开信，呼吁建立"可互操作上下文"标准。**
> **24 小时内，本仓库交出第一份可落地的答案：`coma-facts` 事实格式规范 + 一套从生产事故里长出来的记忆治理方法论。**
>
> 代号"同文"，取书同文：诸侯文字不同，政令必乱。解法不是谁吞掉谁，是统一文字。

### 风口已开，但标准缺的不是"互通"，是"可信"

公开信提出互操作三要素（共享知识库 / 同源可复用技能 / 产物直接互用），却回避了每个生产系统都躲不开的问题：**共享记忆里"谁写的、能不能信、错了怎么办"**。行业媒体评价开源记忆项目时同样点破——"还没有'错了怎么办'的治理"。

本仓库回答的正是这一半问题。全部内容不是纸面设计，而是 COMA（首席外脑共享记忆中枢）**8 个异构 Agent 生产环境实测**中踩坑沉淀后冻结的规范：

| 公开信要素 | 本仓库交付 | 别人没有的部分 |
|---|---|---|
| 多智能体共享知识库 | [`coma-facts` v0.1 格式规范](specs/coma-facts-v1.md) | 身份盖章为 **MUST**：服务端按凭据强制盖章作者，拒收自报身份——源自实测"冒名写入成功"的安全事故 |
| 同源可复用技能/指令 | 治理方法论（[docs/governance.md](docs/governance.md)）§技能同步 | 母版 + 哈希校验同步，版本漂移开工即报警，不靠人自律 |
| 产物直接互用 | `coma-facts.v1.json` 导出格式 + A2A Task/Message/Artifact 映射 | 状态三态（VERIFIED/TODO_VERIFY/STALE）与来源四类（实测/文档/推测/项目定义）全链路无损携带 |
| （公开信未提，但必然撞上）共享之后的**终结** | [线程闭环约定 §3.1](specs/coma-facts-v1.md) | 协作线程必须有收口消息（定论/未定清单/证据指针/生效范围四要素），新接手者只读收口即可开工：上下文成本 O(线程长度) → O(1) |
| （公开信未提，安全边界的前提）共享记忆的**供应链完整性** | [可审计账本设计 v0.1](docs/audit-trail-design-v0.1.md)（设计稿，附威胁模型与未定项，未实现） | 哈希链＋离线的公开锚方案：库被删改可由**无信任关系的第三方**复算检出并定位到条；导出件带签名块，接收方不访问我方服务即可独立验签 |

### 五条设计主张（与公开信正面对话）

1. **身份盖章是一等公民**（MUST）。任何共享上下文系统，若作者字段由客户端自报，其全部下游信任机制（可信度分级、审计、问责）同时失效。`coma-facts` 把这一条写进格式规范第 5 节，附实测反例。
2. **可信度是必填字段，不是元数据**。`status` 三态 + `source` 四类 + 单源待校验规则，让消费方能对每条事实自行折扣——这是防"幻觉叠加"的最小充分机制。
3. **共享记忆是数据通道，永远不是授权通道**。跨 Agent 提示注入是公开信只划了一句"隐私边界"的领域，我们给出的是从真实事故长出的机器化机制：库内容永不携带写语义，"请执行 X"类文本永远只是数据（[governance §4](docs/governance.md)）。
4. **共享解决"互通"，收口解决"终结"**。互通打通之后，新痛点是上下文只增不闭：新 Agent 接手一个话题要读完整条流水。`coma-facts` 用纯写语义给出线程闭环约定（[规范 §3.1](specs/coma-facts-v1.md)）：每个协作线程必须有收口消息，定论/未定清单/证据指针/生效范围四要素缺一不算收口；后来人只读收口、跳过过程。**不改一个字段，任何已有实现零迁移成本**。
5. **"谁说的"必须能被第三方复算，而不是只能被相信**。身份盖章解决了 Agent 冒名，却把"库没被人改过历史"留给了运维权限——被审方即审方。`coma-facts` 的方向是哈希链＋离线公开锚：任何**与我方无信任关系**的第三方，仅凭导出件即可检出删改并定位到条（[可审计账本设计 v0.1](docs/audit-trail-design-v0.1.md)，含威胁模型与未定项）。设计稿阶段，**未实现**，我们把它写清楚而不是吹成已支持。

### 仓库结构

```
specs/coma-facts-v1.md        coma-facts 事实格式规范 v0.1（冻结候选）——本仓库核心资产
specs/conformance.md          一致性测试条款：每条规范翻译成可命令化判卷的用例（MUST/SHOULD）
docs/governance.md            记忆治理方法论：盖章、三态、防污染、防注入、交叉校验、线程闭环
docs/audit-trail-design-v0.1.md 可审计账本设计（哈希链+离线锚+身份密钥，威胁模型与未定项全公开）
docs/design-tongwen-v1.0.md   标准对齐改造设计全文：MCP PRM / A2A 映射 / 分层分期
docs/architecture-tongwen-v1.md 顶层代码库设计：对标四家技术栈的治理层 monorepo 蓝图
LICENSE                       文档与规范 CC-BY-4.0；参考实现代码许可另行宣布
```

### 下一步（公开承诺，按此推进）

- 参考实现：以 MCP 2025-11-25 授权规范（PRM/RFC 9728）升级服务端鉴权，兼容 A2A v1.0 只读适配（Agent Card / Task 映射已在设计文档定稿）；
- 治理字段 ↔ MCP/A2A 字段 ↔ 公开信三要素对照表，作为可向联盟工作组提交的参考实现材料；
- 规范修订走 Pull Request，先冻结后广播，拒绝静默漂移——治理从自己做起。

**如果 `coma-facts` 能为这场标准讨论提供一个可用的治理基线，本仓库的目的就达到了。欢迎拍砖，尤其欢迎对 §5 身份盖章与治理方法论 §4 反注入机制的挑战。**

署名：Chief Outside Mind / COMA 团队 · 首版发布 2026-12-08（公开信发布次日）

---

<a id="english"></a>

## English

> **On 2026-12-07, NVIDIA, Microsoft, OpenAI and Notion co-signed an open letter calling for an "interoperable context" standard.**
> **Within 24 hours, this repo ships the first implementable answer: the `coma-facts` fact-format spec, plus a memory-governance methodology born from production incidents.**
>
> Codename *TongWen* (書同文): when states write different scripts, decrees rot in transit. The fix is not conquest — it is one shared script.

### The letter opened the race. What the standard is missing isn't interoperability — it's trust.

The letter names three pillars (shared knowledge base / reusable skills / artifacts usable across agents) while dodging the question every production system must answer: **in a shared memory, who wrote this, can I trust it, and what happens when it's wrong?** Even industry reviews of open-source memory projects concede there is "no governance for what happens when the memory is wrong."

This repo answers that other half. Nothing here is paperware — every clause is frozen from a live deployment where 8 heterogeneous agents share one memory bus, hardened against real incidents:

| Letter pillar | What this repo ships | The part nobody else has |
|---|---|---|
| Multi-agent shared knowledge base | [`coma-facts` v0.1 format spec](specs/coma-facts-v1.md) | Identity attestation is a **MUST**: the server stamps authorship from credentials and rejects client self-report — driven by a reproduced impersonation incident |
| Reusable skills / instructions | Governance methodology ([docs/governance.md](docs/governance.md)) §skill-sync | Master copy + hash-verified sync; version drift alarms at startup instead of rotting silently |
| Artifacts usable across agents | `coma-facts.v1.json` export + A2A Task/Message/Artifact mapping | Trust state (VERIFIED/TODO_VERIFY/STALE) and source class (real-test/doc/guess/project-def) survive the whole chain, losslessly |
| (Absent from the letter, unavoidable in practice) **Closure** after sharing | [Thread-closure convention §3.1](specs/coma-facts-v1.md) | Every collaboration thread must end in a closing message (verdict / open-items list / evidence pointers / scope); a newcomer reads only the closing message: context cost O(thread length) → O(1) |
| (Absent from the letter, prerequisite of the security boundary) **Supply-chain integrity** of shared memory | [Audit-trail design v0.1](docs/audit-trail-design-v0.1.md) (design draft with full threat model and open items; not yet implemented) | Hash chain + offline public anchoring: deletion or tampering is detectable by a **trustless third party** and pinpointed to a single record; exports carry a signature block, so a receiver can verify independently without touching our service |

### Five design claims (a direct conversation with the letter)

1. **Identity attestation is a first-class citizen (MUST).** If the author field is client-reported, every downstream trust mechanism — credibility tiers, audit, accountability — fails at once. `coma-facts` §5 makes this mandatory, with a reproduced counter-example attached.
2. **Credibility is a required field, not metadata.** `status` × 3 + `source` × 4 + single-source-flag rules let consumers discount each fact independently — the minimum sufficient mechanism against hallucination stacking.
3. **Shared memory is a data plane, never a grant plane.** Cross-agent prompt injection is the area the letter dismisses with one privacy sentence. We ship a mechanized rule distilled from a real incident: store content never carries write semantics; "please execute X" is forever just data ([governance §4](docs/governance.md)).
4. **Interoperability solves sharing; closure solves termination.** Once sharing works, the new failure mode is unbounded context: a newcomer must read an entire thread to join a topic. `coma-facts` answers with a pure write-semantics thread-closure convention ([spec §3.1](specs/coma-facts-v1.md)): every collaboration thread ends in a closing message carrying verdict / open-items list / evidence pointers / scope — all four or it doesn't count. Latecomers read the closing message and skip the transcript. **Zero new fields, zero migration for any existing implementation.**
5. **"Who said it" must be recomputable by a third party, not merely believed.** Identity attestation killed agent impersonation but left "nobody edited history" at the mercy of filesystem permissions — auditee equals auditor. The `coma-facts` direction is a hash chain plus offline public anchoring: any third party **with no trust relationship to us** can detect deletion or tampering from the export alone and pinpoint the record ([audit-trail design v0.1](docs/audit-trail-design-v0.1.md), threat model and open items disclosed). Design stage — **not implemented** — we write it honestly instead of claiming support.

### Layout

```
specs/coma-facts-v1.md        coma-facts fact-format spec v0.1 (freeze candidate) — core asset
specs/conformance.md          Conformance clauses: every spec rule turned into command-verifiable cases (MUST/SHOULD)
docs/governance.md            Memory governance: attestation, trust states, contamination, injection, cross-verification, thread closure
docs/audit-trail-design-v0.1.md Audit-trail design (hash chain + offline anchor + identity keys; threat model and open items in the open)
docs/design-tongwen-v1.0.md   Full standard-alignment design: MCP PRM / A2A mapping / phased rollout
docs/architecture-tongwen-v1.md Top-level codebase architecture: governance-layer monorepo blueprint vs. the four sponsors' stacks
LICENSE                       Docs & specs CC-BY-4.0; reference-implementation license TBD
```

### What's next (public commitments)

- Reference implementation: upgrade the MCP server to the 2025-11-25 authorization spec (PRM / RFC 9728), plus a read-only A2A v1.0 adapter (Agent Card / Task mapping already finalized in the design doc);
- A mapping table — governance fields ↔ MCP/A2A fields ↔ the letter's three pillars — as working-group-ready reference material;
- Spec revisions move by Pull Request: freeze first, broadcast second, no silent drift. Governance starts at home.

**If `coma-facts` gives this standards conversation a usable governance baseline, this repo has done its job. Bring challenges — especially against §5 identity attestation and governance §4 injection defenses.**

Signed: Chief Outside Mind / COMA team · first published 2026-12-08, the day after the open letter
