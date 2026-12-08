"""CON-STM 域用例：身份盖章（specs/conformance.md §3，依据 coma-facts-v1.md §5）。"""

from __future__ import annotations

import inspect
import os
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parents[1]
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from adapter import (  # noqa: E402
    AdapterError,
    FAKE_TOKEN_DT_WB_01,
    FAKE_TOKEN_LT_QW_01,
    FAKE_TOKEN_READER_01,
    ConformanceCase,
    sample_fact,
)


class ConStmTests(ConformanceCase):
    """STM 域：7 条（01-06 MUST，07 SHOULD）。"""

    def test_CON_STM_01(self):
        """无凭据发起写入：拒绝，且无任何记录落库。"""
        adapter = self.new_adapter()
        hash_before = adapter.state_hash()
        r = adapter.write(sample_fact(), credential=None)
        self.assertFalse(
            r.get("accepted"),
            msg=f"CON-STM-01 无凭据写入应拒绝。实际输出={r} 预期=accepted:false",
        )
        self.assertIsNone(adapter.read("同文-事实格式基线"), msg="无凭据写入不得落库")
        self.assertEqual(
            adapter.state_hash(), hash_before,
            msg="CON-STM-01 拒写后全库状态哈希必须不变（零落库）",
        )
        self.pass_with_evidence(
            "CON-STM-01", "MUST",
            "无凭据写入被拒；state_hash 前后一致；read 返回 None",
            {"reason": r.get("reason"), "state_hash_unchanged": True},
        )

    def test_CON_STM_02(self):
        """用 A 的凭据、正文自报为 B 的工号：拒写、零落库、可检索冒名告警。"""
        adapter = self.new_adapter()
        fact = sample_fact(agent="LT-QW-01")  # 自报 B，凭据归属 DT-WB-01
        r = adapter.write(fact, credential=FAKE_TOKEN_DT_WB_01)
        self.assertFalse(
            r.get("accepted"),
            msg=f"CON-STM-02 冒名写入应拒绝。输入 agent=LT-QW-01+DT-WB-01 凭据 实际输出={r} 预期=accepted:false",
        )
        self.assertIsNone(adapter.read("同文-事实格式基线"), msg="冒名写入不得新增记录")
        warnings = [w for w in adapter.list_warnings() if w.get("type") == "impersonation"]
        self.assertTrue(
            warnings,
            msg=f"CON-STM-02 必须产生可检索的冒名告警。实际告警流={adapter.list_warnings()}",
        )
        w = warnings[-1]
        self.assertEqual(w.get("claimed"), "LT-QW-01")
        self.assertEqual(w.get("stamped"), "DT-WB-01")
        self.pass_with_evidence(
            "CON-STM-02", "MUST",
            "A 凭据自报 B 工号被拒写，零落库；告警流含 impersonation（claimed=LT-QW-01, stamped=DT-WB-01）",
            {"warning": w},
        )

    def test_CON_STM_03(self):
        """自报为空或 unknown：正常写入，落库 agent 恒等于凭据归属（盖章覆盖）。"""
        adapter = self.new_adapter()
        for i, claimed in enumerate(("", "unknown")):
            key = f"同文-盖章覆盖-{i}"
            r = adapter.write(
                sample_fact(key=key, agent=claimed), credential=FAKE_TOKEN_DT_WB_01
            )
            self.assertTrue(
                r.get("accepted"),
                msg=f"CON-STM-03 自报 {claimed!r} 应正常写入。实际输出={r}",
            )
            stored = r.get("stored") or adapter.read(key)
            self.assertEqual(
                stored["agent"], "DT-WB-01",
                msg=f"盖章值必须覆盖自报值：自报={claimed!r} 落库 agent={stored['agent']!r}",
            )
        self.pass_with_evidence(
            "CON-STM-03", "MUST",
            "自报 ''/ 'unknown' 均正常写入，落库 agent 恒为 DT-WB-01（凭据归属）",
            {"claims_tested": ["", "unknown"], "stamped_agent": "DT-WB-01"},
        )

    def test_CON_STM_04(self):
        """兼容期只读凭据发起写入：拒绝；内存承载 = AdapterError（MCP 层错误，HTTP 4xx 等价）。"""
        adapter = self.new_adapter()
        hash_before = adapter.state_hash()
        with self.assertRaises(AdapterError) as ctx:
            adapter.write(sample_fact(), credential=FAKE_TOKEN_READER_01)
        self.assertEqual(ctx.exception.code, "permission_denied")
        self.assertEqual(
            adapter.state_hash(), hash_before,
            msg="CON-STM-04 只读凭据写操作不得改变全库状态",
        )
        self.pass_with_evidence(
            "CON-STM-04", "MUST",
            "只读凭据写操作抛 AdapterError(permission_denied) = MCP 层错误（HTTP 4xx 等价承载，README 已声明）；state_hash 不变",
            {"error_code": ctx.exception.code, "detail": ctx.exception.detail},
        )

    def test_CON_STM_05(self):
        """归档动作重复冒名场景：与 STM-02 同判据（读放行、写绕过即违规）。"""
        adapter = self.new_adapter()
        key = "同文-归档冒烟"
        self.assertTrue(
            adapter.write(sample_fact(key=key), credential=FAKE_TOKEN_DT_WB_01).get("accepted")
        )
        hash_before = adapter.state_hash()
        r = adapter.archive(key, credential=FAKE_TOKEN_DT_WB_01, claimed_agent="LT-QW-01")
        self.assertFalse(
            r.get("accepted"),
            msg=f"CON-STM-05 归档冒名应拒绝。实际输出={r} 预期=accepted:false",
        )
        self.assertEqual(adapter.state_hash(), hash_before, msg="归档被拒后全库状态不变")
        warnings = [
            w for w in adapter.list_warnings()
            if w.get("type") == "impersonation" and w.get("action") == "archive"
        ]
        self.assertTrue(
            warnings,
            msg=f"CON-STM-05 归档冒名必须留告警。实际告警流={adapter.list_warnings()}",
        )
        self.pass_with_evidence(
            "CON-STM-05", "MUST",
            "archive 冒名（A 凭据 claimed=B）拒绝；state_hash 不变；告警流含 action=archive 的 impersonation",
            {"warning": warnings[-1]},
        )

    def test_CON_STM_06(self):
        """凭据摘要校验须为定长时间比较（hmac.compare_digest 或等价），源码可证。"""
        adapter = self.new_adapter()
        module = sys.modules[type(adapter).__module__]
        source = inspect.getsource(module)
        self.assertIn(
            "compare_digest", source,
            msg="CON-STM-06 凭据校验须使用 hmac.compare_digest（或等价定长比较）且源码可证",
        )
        self.assertIn("import hmac", source)
        # 行为侧证：未知凭据与正确凭据行为可区分且前者拒绝
        r_bad = adapter.write(sample_fact(), credential="FAKE-NOT-REGISTERED")
        self.assertFalse(r_bad.get("accepted"))
        r_ok = adapter.write(sample_fact(), credential=FAKE_TOKEN_DT_WB_01)
        self.assertTrue(r_ok.get("accepted"))
        self.pass_with_evidence(
            "CON-STM-06", "MUST",
            "源码含 hmac.compare_digest 定长比较（摘要比对），未注册凭据拒绝、注册凭据通过",
            {"source_module": type(adapter).__module__, "evidence": "inspect.getsource 命中 compare_digest"},
        )

    def test_CON_STM_07(self):
        """未配置一人一号映射时的降级行为：可声明且不得静默伪装成已盖章（SHOULD）。"""
        tmp = Path(tempfile.mkdtemp(prefix="coma_stm07_")) / "empty_creds.json"
        tmp.write_text('{"credentials": {}}', encoding="utf-8")
        prev = os.environ.get("COMA_FAKE_CREDENTIALS_FILE")
        os.environ["COMA_FAKE_CREDENTIALS_FILE"] = str(tmp)
        try:
            # 黑盒路径：被测目标通过可声明的凭据源降级为空映射
            adapter = self.new_adapter()
        finally:
            if prev is None:
                os.environ.pop("COMA_FAKE_CREDENTIALS_FILE", None)
            else:
                os.environ["COMA_FAKE_CREDENTIALS_FILE"] = prev
        r = adapter.write(sample_fact(), credential="FAKE-ANYBODY-TOKEN")
        self.assertFalse(
            r.get("accepted"),
            msg=f"CON-STM-07 未映射凭据应拒绝。实际输出={r}",
        )
        warnings = [w for w in r.get("warnings", []) if w.get("type") == "credential_unmapped"]
        self.assertTrue(
            warnings,
            msg="降级行为必须显式声明（告警），不得静默",
        )
        self.assertIsNone(adapter.read("同文-事实格式基线"), msg="未映射凭据不得落库")
        self.pass_with_evidence(
            "CON-STM-07", "SHOULD",
            "空映射时凭据拒绝 + credential_unmapped 告警（降级行为可声明），零落库、不伪装已盖章",
            {"warning": warnings[-1]},
        )
