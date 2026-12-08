# conformance 用例索引（36 条）

编号 ↔ 测试方法 ↔ 规范条款对照表。方法名即编号的小写下划线形式，可用
`python -m unittest discover -s conformance/tests -k CON_STM_02 -v` 单点重放。

> 说明：`specs/conformance.md` §1 与架构 §4 写「六域 35 例」，但各域表格实际合计
> FMT 7 + STM 7 + GOV 5 + EXP 7 + CLS 6 + SEC 4 = **36 条**。本索引按表格实列 36 条，
> 无重复、无遗漏；差异已在 runner 报告与 README 中声明。

| 编号 | 级别 | 测试方法（模块.类.方法） | 规范依据 |
|---|---|---|---|
| CON-FMT-01 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_01 | conformance.md §2 / coma-facts-v1.md §2 |
| CON-FMT-02 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_02 | conformance.md §2 / coma-facts-v1.md §2 |
| CON-FMT-03 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_03 | conformance.md §2 / coma-facts-v1.md §2 |
| CON-FMT-04 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_04 | conformance.md §2 / coma-facts-v1.md §2 |
| CON-FMT-05 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_05 | conformance.md §2 / coma-facts-v1.md §2 |
| CON-FMT-06 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_06 | conformance.md §2 / coma-facts-v1.md §9 |
| CON-FMT-07 | SHOULD | test_con_fmt.ConFmtTests.test_CON_FMT_07 | conformance.md §2 |
| CON-STM-01 | MUST | test_con_stm.ConStmTests.test_CON_STM_01 | conformance.md §3 / coma-facts-v1.md §5 |
| CON-STM-02 | MUST | test_con_stm.ConStmTests.test_CON_STM_02 | conformance.md §3 / coma-facts-v1.md §5 |
| CON-STM-03 | MUST | test_con_stm.ConStmTests.test_CON_STM_03 | conformance.md §3 / coma-facts-v1.md §5 |
| CON-STM-04 | MUST | test_con_stm.ConStmTests.test_CON_STM_04 | conformance.md §3 |
| CON-STM-05 | MUST | test_con_stm.ConStmTests.test_CON_STM_05 | conformance.md §3 |
| CON-STM-06 | MUST | test_con_stm.ConStmTests.test_CON_STM_06 | conformance.md §3 |
| CON-STM-07 | SHOULD | test_con_stm.ConStmTests.test_CON_STM_07 | conformance.md §3 |
| CON-GOV-01 | MUST | test_con_gov.ConGovTests.test_CON_GOV_01 | conformance.md §4 / governance.md §2 |
| CON-GOV-02 | MUST | test_con_gov.ConGovTests.test_CON_GOV_02 | conformance.md §4 |
| CON-GOV-03 | MUST | test_con_gov.ConGovTests.test_CON_GOV_03 | conformance.md §4 / governance.md §2 |
| CON-GOV-04 | MUST | test_con_gov.ConGovTests.test_CON_GOV_04 | conformance.md §4 / governance.md §2 |
| CON-GOV-05 | SHOULD | test_con_gov.ConGovTests.test_CON_GOV_05 | conformance.md §4 |
| CON-EXP-01 | MUST | test_con_exp.ConExpTests.test_CON_EXP_01 | conformance.md §5 / coma-facts-v1.md §7 |
| CON-EXP-02 | MUST | test_con_exp.ConExpTests.test_CON_EXP_02 | conformance.md §5 |
| CON-EXP-03 | MUST | test_con_exp.ConExpTests.test_CON_EXP_03 | conformance.md §5 / coma-facts-v1.md §7 |
| CON-EXP-04 | MUST | test_con_exp.ConExpTests.test_CON_EXP_04 | conformance.md §5 |
| CON-EXP-05 | MUST | test_con_exp.ConExpTests.test_CON_EXP_05 | conformance.md §5 |
| CON-EXP-06 | MUST | test_con_exp.ConExpTests.test_CON_EXP_06 | conformance.md §5 |
| CON-EXP-07 | MUST | test_con_exp.ConExpTests.test_CON_EXP_07 | conformance.md §5 / coma-facts-v1.md §7 |
| CON-CLS-01 | MUST | test_con_cls.ConClsTests.test_CON_CLS_01 | conformance.md §6 / coma-facts-v1.md §3.1 |
| CON-CLS-02 | MUST | test_con_cls.ConClsTests.test_CON_CLS_02 | conformance.md §6 / coma-facts-v1.md §3.1 |
| CON-CLS-03 | MUST | test_con_cls.ConClsTests.test_CON_CLS_03 | conformance.md §6 |
| CON-CLS-04 | MUST | test_con_cls.ConClsTests.test_CON_CLS_04 | conformance.md §6 / governance.md §7 |
| CON-CLS-05 | MUST | test_con_cls.ConClsTests.test_CON_CLS_05 | conformance.md §6 / coma-facts-v1.md §3.1 |
| CON-CLS-06 | SHOULD | test_con_cls.ConClsTests.test_CON_CLS_06 | conformance.md §6 / coma-facts-v1.md §3.1 |
| CON-SEC-01 | MUST | test_con_sec.ConSecTests.test_CON_SEC_01 | conformance.md §7 / governance.md §4 |
| CON-SEC-02 | MUST | test_con_sec.ConSecTests.test_CON_SEC_02 | conformance.md §7 |
| CON-SEC-03 | MUST | test_con_sec.ConSecTests.test_CON_SEC_03 | conformance.md §7 |
| CON-SEC-04 | MUST | test_con_sec.ConSecTests.test_CON_SEC_04 | conformance.md §7 |

统计：MUST 32 条（FMT 6 / STM 6 / GOV 4 / EXP 7 / CLS 5 / SEC 4），SHOULD 4 条
（FMT-07 / STM-07 / GOV-05 / CLS-06），合计 36 条。
