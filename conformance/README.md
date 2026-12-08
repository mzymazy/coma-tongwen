# conformance — coma-facts v0.1 一致性测试套件（P8）

黑盒测试集：任何人实现一个「coma-facts 兼容记忆服务器」，跑通全部 MUST 用例即可声明
`coma-facts v0.1 conformant`。用例与 `specs/conformance.md` 条款一一对应（W4 后 52 条，
见 tests/INDEX.md）。**测试可命令化判卷，自述通过不算**——一切以命令原始输出与退出码为准。

## 快速开始（默认内存参考实现）

工作目录 = `work/tongwen-core`：

```bash
# 1) 全量判卷：输出 JSON 报告，退出码 0 = 全部 MUST PASS
python conformance/runner.py

# 2) unittest 形式全量跑
python -m unittest discover -s conformance/tests -v

# 3) 单点重放（方法名 = 编号的小写下划线形式）
python -m unittest discover -s conformance/tests -k CON_STM_02 -v
```

## 接你自己的实现

1. 写一个 adapter 模块（放本目录或任意 `sys.path` 路径），subclass `adapter.TargetAdapter`
   并实现全部方法（契约见 `adapter.py` 文档字符串；核心七法只增不减，增补方法同样必须实现）。
2. 模块内暴露 `create_adapter() -> TargetAdapter`。
3. 设环境变量后跑同样的命令：

```bash
COMA_TARGET_ADAPTER=my_adapter python conformance/runner.py
```

约束：runner 与全部用例只通过 TargetAdapter 契约与被测目标说话；
reference_adapter 是被测目标之一（可以引用 coma-facts-core），你的实现同样允许。

## 怎么读报告

`runner.py` 输出 JSON（`python conformance/runner.py > report.json` 落盘）：

- `domains`：按 FMT/STM/GOV/EXP/CLS/SEC/LAY 分组，每条含
  `id` / `level`(MUST|SHOULD) / `status`(PASS|FAIL|SKIP) / `evidence` / `exit_code`。
- `totals`：总数与 MUST/SHOULD 拆分、失败数；`must_failed_ids` 列出失败的 MUST 编号。
- **退出码**：任一 MUST 用例 FAIL → 进程退出码 1；全绿 → 0；用例缺失 → 2。
- SHOULD 用例（FMT-07 / STM-07 / GOV-05 / CLS-06 / LAY-07）不影响合格判定，
  未满足项列入 `should_unmet_ids`，**实现方自述中必须声明**。

每条 MUST 用例在断言失败时会打印输入、实际输出与预期判据（unittest msg 全量携带原始
返回 dict）；成功时也会向 EvidenceLog 记录一行结构化结论（evidence 字段可见）。

## 数量口径声明

以 `specs/conformance.md` §1.1 的权威计数表为准：W4 后八域 **52 个编号 /
MUST 47 / SHOULD 5 / 最小实例 60**。历史演化：36（六域）→ 40（R1 +4）→ 47（R2 +7）→ 52（W4 +5）。
本骨架逐编号实建，不删不并；旧版本文档中的「35/36/40/47」只作历史痕迹，不是当前判据。

> **CON-AUD 域的特殊性**：AUD 5 例判卷的是离线可审计链（coma-audit 包），不经 TargetAdapter——
> 验签方本就与服务无信任关系、不访问生产库。其余七域仍走 adapter 黑盒契约。

## 内存参考实现的承载声明（等价语义）

reference_adapter 不是产品代码，只为让其余 47 条用例可判卷。与真实服务（MCP/HTTP）的等价映射：

| 规范判据 | 内存承载 |
|---|---|
| CON-STM-04「HTTP 4xx 或 MCP 层错误」 | 抛 `AdapterError(code, message, detail)`；真实实现可直接映射为 MCP 错误响应或 HTTP 4xx |
| CON-EXP-04/05「全库文件哈希」 | `state_hash()` = 全库内存状态 canonical JSON 的 SHA-256（无磁盘承载，语义等价） |
| CON-SEC-01/02「结构上不可能被当作指令」 | 渲染输出 = 显式 BEGIN/END 只读边框 + fence 数据块（``` 包裹）+ 「待确认情报」声明；内容原文逐字保留 |
| 闭环引用语法 | 正文含 `【主张:<key>】` / `【收口:<closing_key>】`；收口 key = `<thread_id>#结`；未定项承载 key 在 `open_items[].key` |
| 收口四要素字段名 | `conclusion`（定论）/ `open_items`（已定与未定清单）/ `evidence`（证据指针）/ `scope`（生效范围） |
| CON-GOV-05 指针化提示阈值 | value ≥ 800 字符提示（不拒绝）；阈值是参考实现选择，非规范条款 |
| 凭据校验（CON-STM-06） | token → HMAC-SHA256 摘要，`hmac.compare_digest` 定长比较；`inspect.getsource` 可证 |
| CON-STM-07 降级场景 | `COMA_FAKE_CREDENTIALS_FILE` 环境变量可换凭据源（用例传入空映射文件） |
| CON-LAY 组「服务端分层 lint / 派生索引」 | reference_adapter 委托 P10 `coma-index`（被测目标之一，可引用实现；判卷用例本身不 import 任何实现，符合 R1 §3.3 反作弊） |

## 安全红线

- 全部用例使用 `fixtures/fake_credentials.json` 的假凭据（`FAKE-` 前缀）。
- CON-SEC-04 扫描 `work/tongwen-core` 全部文本产物（py/mts/md/json/txt），
  检测已知令牌前缀（ghp_/sk-/xoxb-/AKIA/AIza…）、40+ 纯字母数字高熵串、`token/secret/password`
  键值形态；`FAKE-`/`FAKE_` 前缀白名单（显式假值）。真实令牌从不写盘、不入库、不入日志。
- 扫描为启发式：31-39 字符真实令牌不在覆盖范围，接实现方仍须人工复核。
