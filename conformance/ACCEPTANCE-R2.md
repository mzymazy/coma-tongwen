# R2 落地验收记录（记忆分层与打通边界）

日期：2026-12-09｜执行：DT-WB-01（代行 QW 设计职责）｜状态：**本地工作副本完成、全绿；未 push main，等老板授权**

依据：`work/r2_design/同文设计R2-记忆分层与打通边界-001.md`（设计稿 SHA256=3906ce14…）、R1 已发布基线（main HEAD `2b583e6d`）。
工作副本：`O:/WORKBUDDY/2026-12-08-21-39-22/work/coma-r2-lay/repo/`（从 main 远端字节新建，38 → 46 文件）。

## 1. 交付范围

| 项 | 内容 |
|---|---|
| 规范 | `specs/coma-facts-v1.md` 新增 §10（四层模型、三判据、单权威、可选字段 `invalidation`/`scope`、P10 索引八字段与红线、LAY 对应） |
| 判卷 | `specs/conformance.md` 新增 LAY 组 7 例 + §1.1 权威计数 47/42/5/55；runner 六域→七域；INDEX/README 同步 |
| 实现 | 新增 `packages/coma-index/`（P10 只读派生索引 + 分层 lint + CLI + 14 单测） |
| 架构 | `docs/architecture-tongwen-v1.md` 增 P10 条目；顺手修正 P8 计数 36→47、P5「Fact↔Artifact」→「Fact↔Message data Part / 收口快照↔Artifact」（与 specs §8 一致） |
| 自检 | `verify.py` 六项→七项，新增 P10 单测门禁，conformance 期望 40→47 |

**未碰**：`packages/coma-facts-core/` 全部 9 个文件、`conformance/ref_impl.py/.mjs`、`node_probe.mts`、既有 6 个 test_con_*.py、README/LICENSE/Makefile/verify.ps1、`conformance/ACCEPTANCE-R1.md`。逐文件 SHA256 对照远端 main 全部一致（见 §4）。

## 2. 实测证据（命令原始输出摘要）

```
$ python verify.py
[PASS] Python 单测 10/10        rc=0
[PASS] Node 单测 10/10          rc=0
[PASS] 双语言 CLI 输出逐字节一致  py_rc=0 ts_rc=0 diff=0
[PASS] conformance 47/47 verdict=PASS  rc=0
       totals={total:47, must_total:42, must_failed:0, should_total:5,
               should_unmet:0, passed:47, failed:0, skipped:0}
[PASS] P10 单测 14/14           rc=0
[PASS] 敏感扫描 0 命中            0 findings
[PASS] J1 包内无规范正文副本        0 copy
ALL PASS — 7/7 判据通过；退出码 0
```

LAY 组七条逐条 PASS：L1 私有数据被拒并提示私有库、无失效条件被拒、双权威命中要求降级只读副本、索引仅八字段且零 L1/L0/正文、外部只认 `external-readonly`、指针篡改检出 `CONTENT_HASH_MISMATCH`、大段输出只提示不阻断。

## 3. R2 §5 三条待核事实回填

### ① 各家客户端私有 memory 是否有只读导出接口 — 部分核实（TODO_VERIFY）

- 实测：SSH 到 `laptop`（`<INTERNAL_HOST>`）可读 `<USER_HOME>\.qwen-agent\preferences.json`，137 字节、UTF-8、合法 JSON，顶层四个键 `deletionProtectionEnabled / interjectMode / operationPermissionMode / workspaceDir`（只取键名，未取正文）。
- 结论：**存在文件级只读读取通道**；未找到厂商公开的只读导出 API 证据。按 R2 §5 的降级路径执行——`coma-index` 只登记 Agent 主动上报的条目，功能降级但正确性不受影响。
- 其余客户端（豆包/WorkBuddy/Marvis）私有库导出接口未逐一实测，不宣称已核实。

### ② 其他托管库是否同样覆盖外部写入 — 部分核实（TODO_VERIFY）

- 库内已 VERIFIED：豆包 `.user_skills` 手改 7～40 秒被客户端还原，改文件这条路不通（key=`踩坑-豆包技能目录双份且手改被还原`）。
- 未实测其他托管库是否同样行为，不外推为普遍结论。本包不依赖往私有库写任何东西，因此该疑点不阻塞落地。

### ③ facts.ndjson 的 L0/L1 分级普查 — 已完成（VERIFIED）

只读跑在飞牛真相源 `<NAS_PATH>/center/memory-repo/worktree/facts.ndjson`，脚本 `audit/census_layers.py`（启发式候选判定、不输出 value 正文）：

- 414 条记录 / 296 个唯一 field / 0 解析错误 / 0 条超 2000 码点。
- 记录级：L2 319、L3 74、L1 19、L0 2。
- 唯一 field 级候选：L1 10（9 个是“员工偏好-…”前缀，1 个命中凭据赋值形态）、L3 63、L0 2。
- 占位/测试污染 field 5 个：`smoke_test.workbuddy`、`参考视频拆解样片示例`、`测试垃圾key清理受阻`、`议题-测试楼层机制`、`非法状态测试`（GOV-01 的历史遗留，本单不改 facts.ndjson）。
- **安全发现（需老板处置）**：历史记录 `笔记本千问MCP接入`（ts=2026-12-08T02:09:45+08:00）含一枚明文 Bearer token 赋值（43 字符值）。本记录未复述其值、未写入任何产物、未改库。建议核验该令牌是否仍有效并轮换；这违反「凭据不进共享库」红线，也是 CON-SEC-03 的真实世界反例。

## 4. 变更文件哈希清单

完整 64 位 SHA256 清单放在**仓库外**的 `O:/WORKBUDDY/2026-12-08-21-39-22/work/coma-r2-lay/audit/R2_file_manifest.sha256`（sha256sum 格式，可在仓库根 `sha256sum -c` 复验）。仓库内只留 16 位前缀，避免长哈希串触发自家 CON-SEC-04 高熵扫描——这是 R1 已踩过的坑（key=`踩坑-conformance报告落盘触发自家敏感扫描`）。

| 文件（16 位前缀） | 前缀 |
|---|---|
| specs/coma-facts-v1.md | bec3f93cf9a969a60 |
| specs/conformance.md | cedbb3f35450d8ba |
| docs/architecture-tongwen-v1.md | 3c351a94a1d2701d |
| conformance/runner.py | 305625d1ae3731ab |
| conformance/adapter.py | d63c011c6446d187 |
| conformance/reference_adapter.py | 833379cc402e5bdc |
| conformance/README.md | 340ddce0a0dff39b |
| conformance/tests/INDEX.md | 3481746a8de05dcf |
| conformance/tests/test_con_lay.py | ff722d94b5c853de |
| verify.py | afd0f3322284de063 |
| packages/coma-index/README.md | a09f45484d33440f |
| packages/coma-index/fixtures/layer_cases.json | adfba0b33130ee82 |
| packages/coma-index/python/cli.py | fb890c43d2757ab6 |
| packages/coma-index/python/coma_index/__init__.py | 3adb2e6c2d54190f |
| packages/coma-index/python/coma_index/layers.py | db187a4f26310331 |
| packages/coma-index/python/coma_index/index.py | 03ce6a4f5581604f |
| packages/coma-index/tests/test_index.py | 3f2ff872df6cd397 |

逐文件对照远端 main：上述 17 个为新增或修改；其余 29 个（含 `packages/coma-facts-core/` 全部 9 个文件）哈希逐个不变，零删除。

## 5. 设计澄清与偏离（透明记录）

1. **事实级 `scope` 三值、索引级 `scope` 二值**：R2 §2.1 索引条目只写 `org-internal/external-readonly`，而 §3 的 LAY-02 要求「强制标 `scope=personal`」。本实现把 `personal` 定义为**事实级隔离态**，并规定 L1/personal 条目 MUST NOT 入索引——从而索引仍严格二值，两套表述不再冲突。未改 R2 原文，只在本规范 §10.4 写明。
2. **L0 写入拒绝 vs LAY-07 只提示**：规范 §10.1 要求 L0 MUST NOT 进库（写入拒绝）；LAY-07 的 SHOULD 只针对「大段结构化输出」这类启发式可疑特征，不给写入放行。二者作用域不同。
3. **反作弊边界**：判卷模块 `test_con_lay.py` 与 `ref_impl.py` 零 import 任何被测实现；只有 `reference_adapter`（被测目标之一）引用 P10，与它已引用 P1 的既有形态一致。
4. **未 push main**：R2 涉及已发布规范正文与仓库对外可见内容，按既有红线仍需老板明确授权；本轮只交付本地工作副本与本报告。
5. **对外口径不变**：v0.1 冻结候选、规范与参考实现；禁止说已上线/被采纳/官方兼容/业界首个。

## 6. 待老板拍板

- 是否授权把上述 46 文件一次性（单笔 commit，避免 R1 的分段 push 假失败）推到 `coma-tongwen` main 并触发 CI 复核。
- 是否就 facts.ndjson 中的明文 Bearer token 启动轮换与历史记录处置（本单不碰 facts.ndjson）。
- QW 回归后按原分工做 review（非重做）；他此前的 LAY-01~07 设计与 CON-AUD 预留接线位保持不变。
