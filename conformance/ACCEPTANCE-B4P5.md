# B4 / P5 —— 导出件挂资源 + A2A 只读适配器 · 验收记录

- 日期：2026-12-09
- 基线：main `0ab37ffd`（B1-B3 后 9 判据全绿，`coma-mcp` 27 例）
- 范围：新增 `packages/coma-a2a/`（P5 参考适配器）；`coma-mcp` 增补 `memory://export/coma-facts.v1.json`（B4）；`verify.py` 增第 10 判据并把第 9 判据计数改为 35
- 未动：`specs/*` 条款正文、`conformance` 用例集与计数（52 保持）、生产 `memory-mcp`、`facts.ndjson`、Phase0 已验收代码
- 红线：不写生产库、不部署、不引入任何凭据；两个包**只读**

## 一、交付

| 项 | 内容 | 落点 |
|---|---|---|
| B4 | `memory://export/coma-facts.v1.json`：count 一致、六字段非空、ts 升序、两次读取逐字节一致；默认不写 `exported_at`，`?at=` 显式带时间戳 | `packages/coma-mcp/python/coma_mcp/resources.py`（`build_export`） |
| P5 | Agent Card（三项只读技能 + `extensions` 治理口径 + bearer） | `packages/coma-a2a/python/coma_a2a/card.py` |
| P5 | 映射：Fact→Message、收口→Artifact（四要素 + `evidence_pointer` part）、线程→Task、TaskState 判定 | `packages/coma-a2a/python/coma_a2a/mapping.py` |
| P5 | 适配器：`message/send`（query/recap/roster）、`tasks/get`、`agent/getAuthenticatedExtendedCard`；`rejected` 路径 | `packages/coma-a2a/python/coma_a2a/adapter.py` |
| P5 | 传输：`GET /.well-known/agent-card.json`、`POST /a2a`、`GET /health`（纯标准库） | `packages/coma-a2a/python/coma_a2a/server.py`、`python/cli.py` |
| 判据 | `verify.py` 第 10 判据（coma-a2a 39/39）；第 9 判据 27→35 | `verify.py` |

## 二、判据与原始输出（工作副本，2026-12-09）

### 2.1 coma-mcp 35/35（含 B4 8 例）

```
$ PYTHONUTF8=1 python -m unittest discover -s packages/coma-mcp/tests
...................................
Ran 35 tests in 0.035s
OK
```

`B4Export` 分组 8 例：资源已列出、count==len(facts)、六字段非空、ts 升序、两次读取逐字节一致、
`?at=` 写入 exported_at 且 `deterministic=false`、非法 at → -32602、L0/L1 不进导出且计数为 1。

### 2.2 coma-a2a 39/39

```
$ PYTHONUTF8=1 python -m unittest discover -s packages/coma-a2a/tests
.......................................
Ran 39 tests in 0.055s
OK
```

分组：`KeyParsing` 5、`ClosureSplit` 3、`ThreadState` 5、`ObjectMapping` 4、`AgentCard` 5、
`AdapterReadOnly` 8、`AdapterProtocol` 7、`CrossImplementation` 1、基类 1。

关键断言（逐条对应"不许含糊"的承诺）：

- `test_topic_separates_threads`：同一对工号的多线程靠主题段区分，否则会合并——局限已写进 README，不靠读者踩。
- `test_incomplete_closure_is_not_completed`：收口缺三要素时 TaskState 只能是 `working`，**不允许冒充 completed**。
- `test_instruction_is_rejected` / `test_zero_write_on_refusal`：指令样请求 `rejected`、`artifacts=[]`，且库文件字节前后逐字节相等。
- `test_query_never_leaks_l0_l1`：以 L1 正文当检索词，命中 0。
- `test_visible_set_matches_coma_mcp`：与 `coma-mcp` 的 L0/L1 过滤**实现独立、结果相等**。

### 2.3 A2A HTTP 端到端（独立实例，127.0.0.1:18762）

```
[card] COMA 共享记忆（只读） 1.0 ['memory_query', 'closure_recap', 'roster_lookup']
[send] completed 2 hits
[refuse] rejected ['请执行', '删除']
[get-miss] -32001
[stream] -32004
```

### 2.4 B4 导出件 HTTP 端到端（独立实例，127.0.0.1:18761）

```
[PASS] export count==facts         True 2
[PASS] export deterministic bytes True e8ca936d99fa34a6
[PASS] L0/L1 excluded              True True
[PASS] six fields non-null         True
[PASS] ts ascending                True
```

### 2.5 一键自检 10/10

```
[PASS] Python 单测 10/10                    rc=0
[PASS] Node 单测 10/10                      rc=0
[PASS] 双语言 CLI 输出逐字节一致                    py_rc=0 ts_rc=0 diff=0
[PASS] conformance 52/52 verdict=PASS     rc=0 verdict=PASS totals={'total': 52, 'must_total': 47, 'must_failed': 0, 'should_total': 5, 'should_unmet': 0, 'passed': 52, 'failed': 0, 'skipped': 0}
[PASS] P10 单测 14/14                       rc=0
[PASS] 敏感扫描 0 命中                          0 findings
[PASS] J1 包内无规范正文副本                       0 copy
[PASS] coma-audit 单测 40/40                rc=0
[PASS] coma-mcp 单测 35/35                  rc=0
[PASS] coma-a2a 单测 39/39                  rc=0
----------------------------------------------------------------
ALL PASS — 10/10 判据通过
```

## 三、口径边界（哪些没做，写死在这里）

| 未做 | 原因 | 归属 |
|---|---|---|
| PRM / RFC 9728 + `client_credentials` | 需 NAS 新增授权服务，待拍板 | A2 |
| 公开可写锚（CT-log 式） | 需第三方日志 | W3 续 |
| `Artifact.metadata.attestation` 实签名 | 适配器不持密钥，字段位恒 `null`；签名仍由 `coma-audit` 离线产 | P5→W2 |
| `Message.metadata` 作者标识的**签名** | 字段位已落（`coma.agent`），签名口径需与工作组对齐 | P9 |
| 官方 A2A 参考客户端对接 | 未对接过官方客户端；本记录只证明服务端自洽 | P5 |
| A2A 适配器部署到 NAS | 本批红线：不部署 | P5 |
| `source` 中文枚举 → 英文别名 | 破坏性变更，需升主版本 | P1 |

**一句话**：这一批把映射表里 A2A 侧 9 行 ⚠️ 翻成 ✅，每行附了判据；翻不动的（PRM、公开可写锚、签名）仍原样标着，
不拿"参考实现"冒充"服务已支持"。
