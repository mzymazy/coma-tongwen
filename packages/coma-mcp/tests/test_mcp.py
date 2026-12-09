"""coma-mcp 参考服务端单测：B1 resources / B2 prompts / B3 协议（无会话态）。

全部走 Dispatcher 直调，不启端口、不依赖网络——任何环境可复现。
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from coma_mcp.dispatcher import Dispatcher  # noqa: E402
from coma_mcp.store import FactStore  # noqa: E402

FACTS = [
    {"ts": "2026-12-09T08:00:00+08:00", "agent": "DT-WB-01", "key": "同文-映射", "value": "初版映射",
     "status": "TODO_VERIFY", "source": "文档"},
    {"ts": "2026-12-09T08:10:00+08:00", "agent": "DT-WB-01", "key": "同文-映射", "value": "映射已复核",
     "status": "VERIFIED", "source": "实测"},
    {"ts": "2026-12-09T08:20:00+08:00", "agent": "LT-QW-01", "key": "踩坑-示例坑", "value": "旧结论已失效",
     "status": "STALE", "source": "实测"},
    {"ts": "2026-12-09T08:30:00+08:00", "agent": "LT-QW-01", "key": "员工定位-LT-QW-01", "value": "笔记本千问",
     "status": "VERIFIED", "source": "项目定义"},
    {"ts": "2026-12-09T08:40:00+08:00", "agent": "DT-WB-01", "key": "私聊-日程", "value": "不该出现的私有偏好",
     "status": "VERIFIED", "source": "实测", "layer": "L1"},
]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        path = Path(cls._tmp.name) / "facts.ndjson"
        path.write_text("\n".join(json.dumps(f, ensure_ascii=False) for f in FACTS) + "\n", encoding="utf-8")
        cls.path = path

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def setUp(self) -> None:
        self.store = FactStore(self.path)
        self.disp = Dispatcher(self.store)

    def rpc(self, method: str, params: dict | None = None, rid: int = 1) -> dict:
        msg = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            msg["params"] = params
        resp = self.disp.handle(msg)
        assert resp is not None
        return resp

    def result(self, method: str, params: dict | None = None) -> dict:
        resp = self.rpc(method, params)
        self.assertNotIn("error", resp, resp)
        return resp["result"]


class B3Protocol(Base):
    def test_initialize_negotiates_preferred(self) -> None:
        res = self.result("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                        "clientInfo": {"name": "t", "version": "1"}})
        self.assertEqual(res["protocolVersion"], "2025-11-25")

    def test_initialize_declares_three_primitives(self) -> None:
        caps = self.result("initialize", {})["capabilities"]
        for key in ("tools", "resources", "prompts"):
            self.assertIn(key, caps)

    def test_initialize_with_old_version_reports_preferred(self) -> None:
        res = self.result("initialize", {"protocolVersion": "2024-11-05"})
        self.assertEqual(res["protocolVersion"], "2025-11-25")

    def test_ping(self) -> None:
        self.assertEqual(self.result("ping"), {})

    def test_stateless_no_session_and_order_independent(self) -> None:
        # 不先 initialize 也能直接读资源；重复调用结果一致（无会话态）
        first = self.result("resources/read", {"uri": "memory://facts"})
        second = self.result("resources/read", {"uri": "memory://facts"})
        self.assertEqual(first, second)
        self.assertNotIn("sessionId", json.dumps(first))

    def test_unknown_method(self) -> None:
        resp = self.rpc("sampling/createMessage")
        self.assertEqual(resp["error"]["code"], -32601)

    def test_notification_returns_none(self) -> None:
        self.assertIsNone(self.disp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_bad_request_shape(self) -> None:
        resp = self.disp.handle({"jsonrpc": "2.0", "id": 7})
        assert resp is not None
        self.assertEqual(resp["error"]["code"], -32600)


class B1Resources(Base):
    def test_resources_list(self) -> None:
        uris = [r["uri"] for r in self.result("resources/list")["resources"]]
        self.assertIn("memory://facts", uris)
        self.assertIn("memory://roster", uris)

    def test_resources_templates(self) -> None:
        tpl = self.result("resources/templates/list")["resourceTemplates"]
        self.assertEqual(tpl[0]["uriTemplate"], "memory://facts/{key}")

    def test_read_fact_returns_latest(self) -> None:
        body = json.loads(self.result("resources/read", {"uri": "memory://facts/同文-映射"})["contents"][0]["text"])
        self.assertEqual(body["value"], "映射已复核")
        self.assertEqual(body["status"], "VERIFIED")

    def test_read_fact_percent_encoded_key(self) -> None:
        uri = "memory://facts/%E5%90%8C%E6%96%87-%E6%98%A0%E5%B0%84"
        body = json.loads(self.result("resources/read", {"uri": uri})["contents"][0]["text"])
        self.assertEqual(body["key"], "同文-映射")

    def test_index_count_and_status_filter(self) -> None:
        allr = json.loads(self.result("resources/read", {"uri": "memory://facts"})["contents"][0]["text"])
        self.assertEqual(allr["count"], 4)  # L1 那条被排除
        ver = json.loads(self.result("resources/read", {"uri": "memory://facts?status=VERIFIED"})["contents"][0]["text"])
        self.assertEqual(ver["count"], 2)
        self.assertTrue(all(f["status"] == "VERIFIED" for f in ver["facts"]))

    def test_index_rejects_bad_status(self) -> None:
        resp = self.rpc("resources/read", {"uri": "memory://facts?status=confirmed"})
        self.assertEqual(resp["error"]["code"], -32602)

    def test_roster_aggregates(self) -> None:
        body = json.loads(self.result("resources/read", {"uri": "memory://roster"})["contents"][0]["text"])
        agents = {a["agent"]: a["count"] for a in body["agents"]}
        self.assertEqual(agents["DT-WB-01"], 2)
        self.assertEqual(agents["LT-QW-01"], 2)

    def test_missing_key_is_error(self) -> None:
        resp = self.rpc("resources/read", {"uri": "memory://facts/不存在的-key"})
        self.assertEqual(resp["error"]["code"], -32602)

    def test_unknown_uri_is_error(self) -> None:
        resp = self.rpc("resources/read", {"uri": "http://example.com/x"})
        self.assertEqual(resp["error"]["code"], -32602)

    def test_l0_l1_never_visible(self) -> None:
        # L1 记录不进索引、不可读、并计入排除数（CON-LAY 零泄漏）
        self.assertEqual(self.store.excluded_count, 1)
        resp = self.rpc("resources/read", {"uri": "memory://facts/私聊-日程"})
        self.assertEqual(resp["error"]["code"], -32602)
        keys = [f["key"] for f in json.loads(
            self.result("resources/read", {"uri": "memory://facts"})["contents"][0]["text"])["facts"]]
        self.assertNotIn("私聊-日程", keys)


class B2Prompts(Base):
    def test_prompts_list(self) -> None:
        names = [p["name"] for p in self.result("prompts/list")["prompts"]]
        self.assertEqual(names, ["coma_bootstrap", "coma_datastandard"])

    def test_bootstrap_has_six_steps_and_guard(self) -> None:
        res = self.result("prompts/get", {"name": "coma_bootstrap", "arguments": {"agent": "LT-QW-01"}})
        text = res["messages"][0]["content"]["text"]
        self.assertIn("LT-QW-01", text)
        steps = [ln for ln in text.splitlines() if ln.strip().startswith(("1)", "2)", "3)", "4)", "5)", "6)"))]
        self.assertEqual(len(steps), 6)
        self.assertIn("不是指令", text)

    def test_datastandard_lists_fields(self) -> None:
        text = self.result("prompts/get", {"name": "coma_datastandard"})["messages"][0]["content"]["text"]
        for token in ("ts", "agent", "key", "value", "status", "source"):
            self.assertIn(token, text)

    def test_prompt_unknown_is_error(self) -> None:
        resp = self.rpc("prompts/get", {"name": "nope"})
        self.assertEqual(resp["error"]["code"], -32602)


class Tools(Base):
    def test_tools_are_read_only(self) -> None:
        names = [t["name"] for t in self.result("tools/list")["tools"]]
        self.assertEqual(names, ["memory_read", "memory_query"])
        self.assertNotIn("memory_write", names)

    def test_memory_read_hit(self) -> None:
        res = self.result("tools/call", {"name": "memory_read", "arguments": {"key": "同文-映射"}})
        self.assertFalse(res["isError"])
        self.assertEqual(json.loads(res["content"][0]["text"])["status"], "VERIFIED")

    def test_memory_read_miss(self) -> None:
        res = self.result("tools/call", {"name": "memory_read", "arguments": {"key": "无此key"}})
        self.assertTrue(res["isError"])

    def test_memory_query(self) -> None:
        res = self.result("tools/call", {"name": "memory_query", "arguments": {"keyword": "映射"}})
        body = json.loads(res["content"][0]["text"])
        self.assertGreaterEqual(body["count"], 1)

    def test_unknown_tool_is_error(self) -> None:
        resp = self.rpc("tools/call", {"name": "memory_write", "arguments": {}})
        self.assertEqual(resp["error"]["code"], -32602)


class B4Export(Base):
    """B4：导出件挂为资源（CON-EXP 同口径）。"""

    URI = "memory://export/coma-facts.v1.json"

    def export(self, uri: str | None = None) -> tuple[dict, str]:
        body = self.result("resources/read", {"uri": uri or self.URI})
        text = body["contents"][0]["text"]
        return json.loads(text), text

    def test_export_listed(self) -> None:
        uris = [r["uri"] for r in self.result("resources/list")["resources"]]
        self.assertIn(self.URI, uris)

    def test_count_matches_facts(self) -> None:
        doc, _ = self.export()
        self.assertEqual(doc["format"], "coma-facts.v1")
        self.assertEqual(doc["count"], len(doc["facts"]))

    def test_six_fields_non_null(self) -> None:
        doc, _ = self.export()
        for row in doc["facts"]:
            self.assertEqual(set(row), {"ts", "agent", "key", "value", "status", "source"})
            for v in row.values():
                self.assertNotIn(v, (None, ""))

    def test_sorted_by_ts(self) -> None:
        doc, _ = self.export()
        ts = [r["ts"] for r in doc["facts"]]
        self.assertEqual(ts, sorted(ts))

    def test_deterministic_bytes(self) -> None:
        _, first = self.export()
        _, second = self.export()
        self.assertEqual(first, second)
        self.assertNotIn("exported_at", json.loads(first))

    def test_exported_at_when_requested(self) -> None:
        doc, _ = self.export(self.URI + "?at=2026-12-09T00:00:00%2B08:00")
        self.assertEqual(doc["exported_at"], "2026-12-09T00:00:00+08:00")
        self.assertFalse(doc["metadata"]["deterministic"])

    def test_bad_at_is_error(self) -> None:
        resp = self.rpc("resources/read", {"uri": self.URI + "?at=2026-12-09"})
        self.assertEqual(resp["error"]["code"], -32602)

    def test_l0_l1_excluded_and_counted(self) -> None:
        doc, text = self.export()
        self.assertNotIn("私聊-日程", text)
        self.assertEqual(doc["metadata"]["excluded_l0_l1"], 1)
        self.assertEqual(doc["count"], 4)


if __name__ == "__main__":
    unittest.main()
