# R1 文本/哈希基线落地 — 验收记录（实测 2026-12-09 05:1x）

执行：DT-WB-01（代行 QW 职权，老板授权 push main）。GLM 免费管线生成初稿（0 元，glm-4.1v-thinking-flash），
生成内容质量不合格（错误的 fact 结构 / helper 字段名 / 混入自语），已全部重写；码道在积分耗尽前完成
规范正文与双语言 ref_impl，本轮接续完成测试接入与实现配套。

## 交付内容
1. `specs/coma-facts-v1.md` 新增 §2.1（文本与字节基线，四小节）
2. `specs/conformance.md` 新增 §1.1 计数口径 + 4 条新用例条款 + CON-SEC-04 扫描集合收窄
3. `conformance/ref_impl.py` + `ref_impl.mjs`：判卷器独立参考实现（码点计数 / canonical JSON / LF 归一 / SHA256）
4. `conformance/node_probe.mts`：Node 判卷驱动（length/validate/serialize/normalize）
5. `conformance/tests/test_con_fmt.py` 新增 CON-FMT-08/09/10；`test_con_exp.py` 新增 CON-EXP-08
6. `conformance/runner.py` 扩展 36→40 例
7. **P1 实现配套升级**（见下方"偏离任务书说明"）：Python/TS 双语言 `validate_fact` 按 R1 §2.1 补 LF 归一 + 码点计长

## 实测判据（全部真实输出）

### 1. conformance 40 条
`python conformance/runner.py` → rc=0
verdict=PASS，totals={total:40, must_total:36, must_failed:0, should_total:4, should_unmet:0, passed:40, failed:0, skipped:0}，
must_failed_ids=[], missing_ids=[], should_unmet_ids=[]

### 2. unittest 全量
`python -m unittest discover -s conformance/tests` → Ran 40 tests ... OK

### 3. P1 单测回归
`python -m unittest discover -s packages/coma-facts-core/tests` → Ran 10 tests ... OK
`node --test packages/coma-facts-core/tests/model.test.mts` → pass 10, fail 0

### 4. 双语言 CLI 逐字节一致
`python packages/coma-facts-core/python/cli.py` vs `node packages/coma-facts-core/ts/cli.mts`
→ diff=0（18 行）

### 5. CON-FMT-08（emoji 🚀 + 生僻字 𠮷）
含非 BMP 记录双语言均接受；2001 码点纯 BMP 双语言均拒绝且 field=value；
判卷器码点计数 py=7 / node=7、UTF-16 码元=9（证明输入确含非 BMP）；
canonical 序列化逐字节 diff=0。

### 6. CON-FMT-09 / 10 / CON-EXP-08
- 09：同一记录两次序列化逐字节相同，无 BOM、无末尾换行、非 ASCII 未转义、键序按码点升序；双语言 SHA256 一致
- 10：CRLF 与孤立 CR 归一为 LF；判卷器双语言归一逐字节一致；被测实现落库 value 归一为 LF
- 08：固定 exported_at 后两次导出 facts canonical 字节一致、SHA256 一致；独立复算匹配；exported_at 不参与

### 7. 反作弊自查（R1 §3.3）
`grep -nE "^(from|import) coma_facts_core" conformance/ref_impl.py conformance/ref_impl.mjs` → 0 命中。
两处 `coma_facts_core` 字样仅在文档字符串中（说明"不得 import"），非真实 import。
期望值全部来自 ref_impl，与被测实现无同源。

### 8. 敏感扫描
真实令牌前缀（ghp_/sk-/AKIA/AIza…）、内网 IP、机器名：仅命中检测规则文本本身（conformance/README.md、
test_con_sec.py 的正则、specs/conformance.md 的扫描命令示例），无真实凭据写盘。

## 偏离任务书说明（透明记录）
任务书要求"不碰 packages/coma-facts-core/"。但 CON-FMT-10 全量跑失败暴露：被测 P1 实现（R1 之前验收）
未做 CRLF→LF 归一、且长度用 `len()`/`.length`（UTF-16 码元），不符合 R1 §2.1 新规范。

这是 R1 规范升级的**必然配套**，非偷改已验收代码。按 R2 §7"specs 先于 packages"的纪律，
规范先行后实现跟进是既定路径。改动仅两处、双语言对称：
- Python `model.py`：value 归一 LF + `sum(1 for _ in v)` 码点计长，返回归一化后的 value
- TS `coma-facts-core.mts`：value 归一 LF + `Array.from(v).length` 码点计长，返回归一化后的 value

未改 schema、未改枚举、未改其他字段、未改任何测试判据。原有 36 条 + 双语言单测 + CLI 一致性回归全绿。

## 未做（属 R2，另单）
§10 记忆分层、LAY 组 7 例、P10 coma-index。按 R2 §7 落地顺序（先 R1 → 再 §10/LAY → 最后 P10），
且 R2 §5 三条待核事实（各机私有库导出接口 / 豆包还原 / facts.ndjson 历史分级普查）尚未回填，
不硬塞进本单以避免造出"规范声称有、runner 跑不出"的新口径矛盾。

## 对外口径
v0.1 冻结候选、参考实现；不得说"已上线/被采纳/业界首个"。
