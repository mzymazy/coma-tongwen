# conformance 用例索引（W4 后 52 条）

编号 ↔ 测试方法 ↔ 规范条款对照表。方法名即编号的小写下划线形式，可用
`python -m unittest discover -s conformance/tests -k CON_AUD_04 -v` 单点重放。

> 计数权威口径在 `specs/conformance.md` §1.1：**52 个编号 / MUST 47 / SHOULD 5 /
> 最小实例 60**。历史演化 36（六域）→ 40（R1）→ 47（R2，新增 LAY 组）→ 52（W4，新增 AUD 组）。

| 编号 | 级别 | 测试方法（模块.类.方法） | 规范依据 |
|---|---|---|---|
| CON-FMT-01 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_01 | conformance.md §2 / coma-facts-v1.md §2 |
| CON-FMT-02 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_02 | conformance.md §2 |
| CON-FMT-03 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_03 | conformance.md §2 |
| CON-FMT-04 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_04 | conformance.md §2 |
| CON-FMT-05 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_05 | conformance.md §2 / §2.1.2 |
| CON-FMT-06 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_06 | conformance.md §2 / coma-facts-v1.md §9 |
| CON-FMT-07 | SHOULD | test_con_fmt.ConFmtTests.test_CON_FMT_07 | conformance.md §2 |
| CON-FMT-08 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_08 | conformance.md §2 / coma-facts-v1.md §2.1 |
| CON-FMT-09 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_09 | conformance.md §2 / coma-facts-v1.md §2.1.3 |
| CON-FMT-10 | MUST | test_con_fmt.ConFmtTests.test_CON_FMT_10 | conformance.md §2 / coma-facts-v1.md §2.1.1 |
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
| CON-EXP-08 | MUST | test_con_exp.ConExpTests.test_CON_EXP_08 | conformance.md §5 / coma-facts-v1.md §2.1.4 |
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
| CON-LAY-01 | MUST | test_con_lay.ConLayTests.test_CON_LAY_01 | conformance.md §8 / coma-facts-v1.md §10.1 |
| CON-LAY-02 | MUST | test_con_lay.ConLayTests.test_CON_LAY_02 | conformance.md §8 / coma-facts-v1.md §10.2 |
| CON-LAY-03 | MUST | test_con_lay.ConLayTests.test_CON_LAY_03 | conformance.md §8 / coma-facts-v1.md §10.3 |
| CON-LAY-04 | MUST | test_con_lay.ConLayTests.test_CON_LAY_04 | conformance.md §8 / coma-facts-v1.md §10.5 |
| CON-LAY-05 | MUST | test_con_lay.ConLayTests.test_CON_LAY_05 | conformance.md §8 / coma-facts-v1.md §10.5 |
| CON-LAY-06 | MUST | test_con_lay.ConLayTests.test_CON_LAY_06 | conformance.md §8 / coma-facts-v1.md §10.5 |
| CON-LAY-07 | SHOULD | test_con_lay.ConLayTests.test_CON_LAY_07 | conformance.md §8 / coma-facts-v1.md §10.1 |
| CON-AUD-01 | MUST | test_con_aud.ConAudTests.test_CON_AUD_01 | conformance.md §9 / 审计设计 §6 |
| CON-AUD-02 | MUST | test_con_aud.ConAudTests.test_CON_AUD_02 | conformance.md §9 / 审计设计 §2.1 |
| CON-AUD-03 | MUST | test_con_aud.ConAudTests.test_CON_AUD_03 | conformance.md §9 / 审计设计 §2.2 |
| CON-AUD-04 | MUST | test_con_aud.ConAudTests.test_CON_AUD_04 | conformance.md §9 / 审计设计 §2.1 |
| CON-AUD-05 | MUST | test_con_aud.ConAudTests.test_CON_AUD_05 | conformance.md §9 / 审计设计 §2.3 |

统计：MUST 47 条（FMT 9 / STM 6 / GOV 4 / EXP 8 / CLS 5 / SEC 4 / LAY 6 / AUD 5），
SHOULD 5 条（FMT-07 / STM-07 / GOV-05 / CLS-06 / LAY-07），合计 52 条。
