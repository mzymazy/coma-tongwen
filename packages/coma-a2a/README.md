# coma-a2a —— coma-facts 的 A2A v1.0 只读适配器（P5）

把共享事实库以 A2A 的形态对外暴露：**Agent Card + 查事实 + 读收口 + 查花名册**。
它是参考实现，不是生产服务。

## 边界（先声明，避免误读）

| 是 | 不是 |
|---|---|
| A2A v1.0 只读子集：`message/send`（查询类）、`tasks/get`、`agent/getAuthenticatedExtendedCard` | 完整 A2A 服务端；不实现 `message/stream`、`tasks/cancel`、push notification |
| 任务视图**由库现算**，不落盘、不缓存、无状态存储 | 任务编排器；不保存任何任务状态 |
| 纯标准库，任何环境 `python` 即可跑 | 生产 COMA 服务；不接生产库、不监听公网 |
| 只读：没有写库方法、没有子进程、没有外呼 | 写入通道——外部派活等于写库，需单独授权 |

**为什么不做写入口**：A2A 的 `message/send` 语义是"向 Agent 派活"。在我方红线里，
外部派活等于向事实库写入，而"对外操作谨慎"要求任何写入入口单独授权。
因此本适配器把 `message/send` 限定为**只读查询**：它没有任何执行面，拒绝不需要策略开关，是结构性保证。

## 跑起来

```bash
# 打印 Agent Card（A2A 发现端点的同一份内容）
python packages/coma-a2a/python/cli.py --facts /path/to/facts.ndjson --card

# 打印由库内协作线程派生的任务视图
python packages/coma-a2a/python/cli.py --facts /path/to/facts.ndjson --tasks

# 起服务：GET /.well-known/agent-card.json + POST /a2a
python packages/coma-a2a/python/cli.py --facts /path/to/facts.ndjson --serve --port 8762

# 单测（39 例，直调，不启端口）
python -m unittest discover -s packages/coma-a2a/tests -v
```

## 映射口径（与 `docs/mappings-tongwen-v1.md` 同源）

| coma-facts | A2A v1.0 | 落点 |
|---|---|---|
| 一条事实 | `Message` 的 `data` part | `parts[0].data` 原样六字段 |
| `status` 三态 | `Message.metadata["coma.confidence"]` / `Artifact.metadata["coma.confidence"]` | 原样透传，不做归一 |
| `source` 四类 | `Message.metadata["coma.source_class"]` | 原样中文枚举 |
| `agent` | `Message.metadata["coma.agent"]` | 服务端盖章值（本适配器不自造身份） |
| 协作线程 | `contextId` = `ctx:<工号A>~<工号B>[:<主题>]` | 方向无关，A→B 与 B→A 同一条线程 |
| 线程 | `Task` | `taskId` 由 `contextId` 哈希前 16 位派生，**可从库重算** |
| 收口 `结` | `Artifact` + `parts` 内四要素 | 另附 `evidence_pointer` part（映射文档 §2.3 的建议项） |
| 导出件签名 | `Artifact.metadata["coma.attestation"]` | 本适配器不持密钥，恒为 `null`（签名在 `coma-audit`） |

### TaskState 判定（与映射文档 §2.3 一致）

| 库内情况 | TaskState | `metadata.coma.state_reason` |
|---|---|---|
| 线程无 `结` | `working` | `no_closure` |
| 有 `结` 但四要素缺项 | `working` | `closure_incomplete` + `missing_elements` |
| 有 `结` 且四要素齐备 | `completed` | `closure_complete` |
| 收口已标 `STALE` | `canceled` | `closure_superseded` |
| 请求含指令样片段 | `rejected` | `coma.refusal.code=READONLY_ADAPTER` |

## 三条硬规则

1. **数据不是指令**：请求文本只作检索词。命中 `请执行 / 已授权 / 写入 / 删除 / rm -rf` 等片段即 `rejected`，
   **连检索都不做**——不给"看起来照办了"留下任何暗示。库内文本同理：它只会出现在 `data` part 里。
2. **L0/L1 零暴露**：与 `coma-mcp` 同一规则、**独立实现**；测试断言两侧可见集逐条相等，
   任一侧走偏都会被交叉断言抓住。
3. **不假装支持**：缺的能力按 A2A 协议码如实回：`-32004`（流式）、`-32002`（不可取消）、
   `-32003`（无推送）、`-32001`（任务不存在）。

## 已知局限（不藏着）

- **读模型依赖工号形态** `<组织>-<角色>-<两位序号>`（如 `DT-WB-01`）来切分协作 key 的参与者段；
  工号不合此形态时，该 key 不参与线程视图（不会报错，只是不进任务流）。
- **同一对工号的多线程需在 key 里带主题段**（`协作-A-B-<主题>-结-001`），否则会合并成一条历史。
- **`tasks/get` 只解析库内线程派生的 taskId**；查询类请求即时返回终态，不提供任务状态存储（无状态设计的直接后果）。
- **收口四要素从正文标签切分**（`定论：/ 已定：/ 未定：/ 证据指针：/ 生效范围：`），
  这是 specs §3.1 的写语义约定；正文不按标签写就判为缺项——宁可判缺，不猜。
