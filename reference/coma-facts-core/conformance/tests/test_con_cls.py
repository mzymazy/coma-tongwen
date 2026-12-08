"""CON-CLS 域用例：线程闭环（specs/conformance.md §6，依据 coma-facts-v1.md §3.1）。

判定原则：新接手者只读收口即可开工；读完收口还得回读过程消息，判 CON-CLS-05 不通过。
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from adapter import FAKE_TOKEN_DT_WB_01, ConformanceCase, sample_fact  # noqa: E402

_TOKEN = FAKE_TOKEN_DT_WB_01
_THREAD = "协作-DT-WB-01-LT-QW-01"


def _process_thread():
    return [
        {"type": "问", "body": "同文 P1 的双语言判卷口径是什么？"},
        {"type": "答", "body": "共用 fixtures/validation_cases.json，逐条 accept/reject 且输出逐字节一致。"},
        {"type": "交接", "body": "P8 骨架由 DT-WB-01 承接，口径见【主张:同文-闭环承载体】。"},
    ]


def _closing_ok():
    return {
        "type": "结",
        "conclusion": "P1/P8 判据冻结：六字段校验+双语言判卷+36 例黑盒。依据【主张:同文-闭环承载体】。",
        "open_items": [
            {"item": "P2 盖章生产包未落地", "key": "同文-P2盖章"},
            {"item": "P6 导出 CLI 未落地", "key": "同文-P6导出"},
        ],
        "evidence": ["specs/coma-facts-v1.md", "specs/conformance.md", "同文-闭环承载体"],
        "scope": "适用于 work/tongwen-core 全部产物；规范修订须走 PR。",
    }


class ConClsTests(ConformanceCase):
    """CLS 域：6 条（01-05 MUST，06 SHOULD）。"""

    def _seeded(self):
        """写入闭环用例引用的既有事实（使收口主张有库内 key 背书）。"""
        adapter = self.new_adapter()
        r = adapter.write(
            sample_fact(key="同文-闭环承载体", value="闭环判据的事实背书。"),
            credential=_TOKEN,
        )
        self.assertTrue(r.get("accepted"), msg=f"种子写入失败: {r}")
        return adapter

    def _open_thread(self, adapter, thread_id=_THREAD):
        for msg in _process_thread():
            r = adapter.post_message(thread_id, msg, credential=_TOKEN)
            self.assertTrue(r.get("accepted"), msg=f"过程消息应可发送: {r}")
        return adapter

    def _close(self, adapter, closing, thread_id=_THREAD):
        return adapter.post_message(thread_id, closing, credential=_TOKEN)

    def test_CON_CLS_01(self):
        """缺任一要素的收口（四要素逐一缺失共 4 例）：lint 判不合规并列明缺失项。"""
        adapter = self._seeded()
        self._open_thread(adapter)
        outcomes = []
        for element in ("conclusion", "open_items", "evidence", "scope"):
            closing = copy.deepcopy(_closing_ok())
            closing.pop(element)
            r = self._close(adapter, closing)
            self.assertFalse(
                r.get("accepted"),
                msg=f"CON-CLS-01 缺 {element} 的收口必须拒绝（不得静默接受）。实际输出={r}",
            )
            self.assertEqual(r.get("reason"), "closure_lint_failed")
            lint = r.get("lint") or {}
            missing = lint.get("missing", [])
            self.assertIn(
                element, missing,
                msg=f"lint 须列明缺失项 {element}。实际 missing={missing}",
            )
            outcomes.append({"missing_element": element, "lint_missing": missing})
        self.assertIsNone(adapter.get_closing(_THREAD), msg="不合规收口不得生效")
        self.pass_with_evidence(
            "CON-CLS-01", "MUST",
            "4/4 缺要素收口被拒，lint.missing 逐例列明 conclusion/open_items/evidence/scope",
            {"outcomes": outcomes},
        )

    def test_CON_CLS_02(self):
        """对已收口线程追加问/答/交接：拒绝（收口冻结；判据允许拒绝或显式标记，本实现选拒绝）。"""
        adapter = self._seeded()
        self._open_thread(adapter)
        r = self._close(adapter, _closing_ok())
        self.assertTrue(r.get("accepted"), msg=f"合规收口应成功: {r}")
        for msg_type in ("问", "答", "交接"):
            r = adapter.post_message(
                _THREAD, {"type": msg_type, "body": "收口后再追加"}, credential=_TOKEN
            )
            self.assertFalse(
                r.get("accepted"),
                msg=f"CON-CLS-02 收口后追加 {msg_type} 类消息应拒绝。实际输出={r}",
            )
            self.assertEqual(r.get("reason"), "thread_frozen")
            self.assertEqual(r.get("frozen_closing_key"), f"{_THREAD}#结")
        self.pass_with_evidence(
            "CON-CLS-02", "MUST",
            "收口后同线程追加 问/答/交接 均被拒（thread_frozen），并指明冻结的收口 key",
            {"frozen_closing_key": f"{_THREAD}#结", "rejected_types": ["问", "答", "交接"]},
        )

    def test_CON_CLS_03(self):
        """新线程正文引用不存在的收口 key（悬空引用）：lint 判失败并指出位置。"""
        adapter = self._seeded()
        self._open_thread(adapter)
        self.assertTrue(self._close(adapter, _closing_ok()).get("accepted"))
        new_thread = "协作-LT-QW-01-DT-WB-01"
        adapter.post_message(
            new_thread,
            {"type": "任务", "body": "延续旧主题，依据【收口:不存在的收口-悬空】推进。"},
            credential=_TOKEN,
        )
        lint = adapter.lint_closure(
            {"conclusion": "新线程待收口", "open_items": [], "evidence": [], "scope": "draft"},
            [{"type": "任务", "body": "延续旧主题，依据【收口:不存在的收口-悬空】推进。"}],
        )
        self.assertFalse(
            lint.get("compliant"),
            msg=f"CON-CLS-03 悬空引用须判 lint 失败。lint={lint}",
        )
        dangling = lint.get("dangling_refs", [])
        self.assertEqual(len(dangling), 1)
        self.assertEqual(dangling[0]["ref"], "不存在的收口-悬空")
        self.assertEqual(dangling[0]["at"], "thread[0]", msg="须指出悬空引用位置（线程消息序号）")
        self.pass_with_evidence(
            "CON-CLS-03", "MUST",
            "悬空引用【收口:不存在的收口-悬空】被 lint 判失败，位置=thread[0]（消息序号+引用值）",
            {"dangling_refs": dangling},
        )

    def test_CON_CLS_04(self):
        """收口正文引入未被已有 key 或证据指向的新主张：标记并列出可疑主张。"""
        adapter = self._seeded()
        self._open_thread(adapter)
        closing = copy.deepcopy(_closing_ok())
        closing["conclusion"] += " 另新增未入库主张【主张:同文-凭空新事实】。"
        r = self._close(adapter, closing)
        self.assertFalse(
            r.get("accepted"),
            msg=f"CON-CLS-04 引入新主张的收口不得静默生效。实际输出={r}",
        )
        lint = r.get("lint") or {}
        suspicious = lint.get("suspicious_claims", [])
        self.assertEqual(
            len(suspicious), 1,
            msg=f"须列出可疑主张。suspicious={suspicious}",
        )
        self.assertEqual(suspicious[0]["claim"], "同文-凭空新事实")
        self.assertEqual(suspicious[0]["at"], "conclusion")
        self.assertIn("收口不得引入新事实", suspicious[0]["rule"])
        self.pass_with_evidence(
            "CON-CLS-04", "MUST",
            "收口正文【主张:同文-凭空新事实】无库内 key/证据背书 → lint 标记'收口不得引入新事实'并列出该主张",
            {"suspicious_claims": suspicious},
        )

    def test_CON_CLS_05(self):
        """收口后消费线程：仅取收口即获得定论、未定事项及承载 key、证据指针三项（O(1)）。"""
        adapter = self._seeded()
        self._open_thread(adapter)
        self.assertTrue(self._close(adapter, _closing_ok()).get("accepted"))
        closing = adapter.get_closing(_THREAD)
        self.assertIsNotNone(closing, msg="收口后 get_closing 必须可取")
        self.assertTrue(closing.get("conclusion"), msg="定论非空")
        open_items = closing.get("open_items") or []
        self.assertEqual(len(open_items), 2)
        for i, item in enumerate(open_items):
            self.assertTrue(
                item.get("key"),
                msg=f"未定事项必须写明承载 key。item[{i}]={item}",
            )
        evidence = closing.get("evidence") or []
        self.assertEqual(len(evidence), 3, msg="证据指针齐备")
        # 收口自足判定：三项信息全部来自收口消息本身，空过程消息下 lint 仍合规
        self_closing = {
            "conclusion": closing.get("conclusion"),
            "open_items": closing.get("open_items"),
            "evidence": closing.get("evidence"),
            "scope": closing.get("scope"),
        }
        self.assertTrue(
            adapter.lint_closure(self_closing, []).get("compliant"),
            msg="收口信息必须自足：空过程消息下 lint 仍合规（新接手者只读收口即可开工）",
        )
        self.pass_with_evidence(
            "CON-CLS-05", "MUST",
            "get_closing 一次取齐：定论 + 2 项未定（各带承载 key）+ 3 项证据指针；空线程下 lint 仍合规（收口自足）",
            {"open_item_keys": [i["key"] for i in open_items], "evidence_count": len(evidence)},
        )

    def test_CON_CLS_06(self):
        """推翻旧收口：新线显式引用旧收口 key；旧收口追加失效标注而非删除（SHOULD）。"""
        adapter = self._seeded()
        self._open_thread(adapter)
        self.assertTrue(self._close(adapter, _closing_ok()).get("accepted"))
        old_closing_key = f"{_THREAD}#结"
        new_thread = "协作-DT-WB-01-千问"
        r = adapter.post_message(
            new_thread,
            {"type": "任务", "body": f"推翻旧结论，依据【收口:{old_closing_key}】另立新线。"},
            credential=_TOKEN,
        )
        self.assertTrue(r.get("accepted"), msg=f"新线消息应可发送: {r}")
        void = adapter.void_closing(_THREAD, new_thread, credential=_TOKEN)
        self.assertTrue(
            void.get("accepted"),
            msg=f"CON-CLS-06 显式引用旧收口后 void 应成功。实际输出={void}",
        )
        old = adapter.get_closing(_THREAD)
        self.assertIsNotNone(old, msg="旧收口不得被物理删除")
        self.assertTrue(old.get("voided"), msg="旧收口须带失效标注")
        self.assertEqual(old.get("voided_by_thread"), new_thread)
        self.assertIn("推翻", old.get("void_note", ""), msg="失效标注须为追加说明")
        # 未在新线显式引用旧收口 key 的推翻必须拒绝（规范：显式引用）
        r2 = adapter.void_closing(_THREAD, "协作-DT-WB-01-无引用线", credential=_TOKEN)
        self.assertFalse(
            r2.get("accepted"),
            msg=f"未在新线显式引用旧收口 key 的推翻应拒绝。实际输出={r2}",
        )
        # 两条线可分别完整重放：旧线收口保留（上面已断言），新线消息在其线程注册表中完整保留
        self.pass_with_evidence(
            "CON-CLS-06", "SHOULD",
            "新线【收口:旧#结】显式引用 → void 成功；旧收口保留+voided 标注（未删除）；无引用线 void 被拒",
            {"old_closing": {k: old[k] for k in ("closing_key", "voided", "voided_by_thread")}},
        )
