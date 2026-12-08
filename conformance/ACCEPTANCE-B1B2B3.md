# B1 / B2 / B3 —— MCP 原语与协议升级 · 验收记录

- 日期：2026-12-09
- 基线：R2+W4 main `07372935`（9 判据前的 8 判据全绿，`conformance` 52/52）
- 范围：新增 `packages/coma-mcp/`（参考服务端）；修复 `verify.py` 判据计数硬编码（8/8 → 动态 N/N）并新增第 9 判据
- 未动：`specs/*` 条款正文、`conformance` 用例集与计数（52 保持）、生产 `memory-mcp`、`facts.ndjson`、Phase0 已验收代码
- 红线：不写生产库、不部署、不引入任何凭据；本包**只读**

## 一、交付

| 项 | 内容 | 落点 |
|---|---|---|
| B1 | `resources`：`memory://facts`、`memory://facts/{key}`、`memory://roster` + URI 模板 | `coma_mcp/resources.py`、`store.py` |
| B2 | `prompts`：`coma_bootstrap`（六动作）、`coma_datastandard` | `coma_mcp/prompts.py` |
| B3 | 协议协商 2025-11-25 + **无会话态**（不生成 session id、不记忆客户端能力） | `coma_mcp/protocol.py`、`dispatcher.py`、`server.py` |
| 传输 | stdio + Streamable HTTP（纯标准库）；`Accept: text/event-stream` 走单事件 SSE | `coma_mcp/server.py` |
| 判据 | `verify.py` 第 9 判据；汇总行改为动态计数 | `verify.py` |

## 二、判据与原始输出（工作副本，2026-12-09）

### 2.1 单测 27/27

```
$ PYTHONUTF8=1 python -m unittest discover -s packages/coma-mcp/tests -v
...
Ran 27 tests in 0.030s
OK
```

分组：`B1Resources` 9 例、`B2Prompts` 4 例、`B3Protocol` 8 例、`Tools` 5 例、基类 1 例（临时库构建）。

### 2.2 真实 HTTP 端到端 11/11（独立实例，127.0.0.1:18761）

```
[PASS] HTTP initialize 200 + 2025-11-25        200 application/json; charset=utf-8
[PASS] capabilities 含 resources/prompts/tools
[PASS] resources/list 含 facts+roster          ['memory://facts', 'memory://roster']
[PASS] templates 含 memory://facts/{key}
[PASS] resources/read 单条事实
[PASS] status 过滤只剩 1 条                    {'count': 1, ...}
[PASS] L1 记录不可读(拒)                       -32602
[PASS] prompts/list 两个
[PASS] bootstrap 六动作+数据边界
[PASS] SSE 分支可返回同一响应                   text/event-stream
[PASS] 通知 202 无正文                          202
E2E PASS (11/11)
```

### 2.3 一键自检 9/9

```
[PASS] Python 单测 10/10
[PASS] Node 单测 10/10
[PASS] 双语言 CLI 输出逐字节一致              diff=0
[PASS] conformance 52/52 verdict=PASS
[PASS] P10 单测 14/14
[PASS] 敏感扫描 0 命中
[PASS] J1 包内无规范正文副本
[PASS] coma-audit 单测 40/40
[PASS] coma-mcp 单测 27/27
ALL PASS — 9/9 判据通过
```

## 三、逐项判据（对应 specs 条款）

| 条款 | 判据 | 证据 |
|---|---|---|
| §10.1 L0/L1 MUST NOT 进共享库与派生索引 | L1 记录不进索引、`resources/read` 拒绝、`excluded_l0_l1=1` | `test_l0_l1_never_exposed`、E2E 第 7 项 |
| §3 只追加 | 同 key 两条 → 读取返回最后一条 | `test_read_fact_returns_latest` |
| §4 key 命名 | 中文 key 往返无损（percent-encode 可读） | `test_read_fact_percent_encoded_key` |
| §2 三态 | `?status=` 过滤只返回该态；非法态 4xx 语义（-32602） | `test_index_count_and_status_filter`、`test_index_rejects_bad_status` |
| §6/§7（prompts） | 六动作齐备 + 数据边界声明 | `test_bootstrap_has_six_steps_and_guard` |
| §4 安全铁律 | 只读工具集，无 `memory_write` | `test_tools_are_read_only`、`test_unknown_tool_is_error` |
| B3 无会话态 | 不先 `initialize` 亦可读；重复调用结果一致；响应无 session | `test_stateless_no_session_and_order_independent` |

## 四、口径说明（防夸大）

- 六动作此前只存在于设计文档的一句话（"第 0 步开工检查六动作"），**仓库内没有枚举**。本次是**首次成文枚举**，
  逐条对应 `docs/governance.md` §1-§7 的可执行化，不是凭空引入外部流程。
- `conformance` 计数 **仍是 52**，本包单测不计入黑盒判卷——它测的是"参考服务端实现了原语"，
  不是"规范判卷通过"。两者不可混为一个数。
- 本包**未接入生产**。`memory-mcp` 现状不变（仍只暴露 tools，`transition` 模式）。
  对外只能说"参考实现已具备 resources/prompts 与 2025-11-25 协商"，不能说"服务端已支持"。

## 五、后续（本包内）

- `resources/subscribe` 与服务端推送：需要长连接与并发模型，暂不做；
- 接生产：需先在独立端口与只读副本上跑，再做灰度；写路径与鉴权必须仍由 A 层负责；
- A2A adapter（P5）可直接复用本包的分发层做只读映射。
