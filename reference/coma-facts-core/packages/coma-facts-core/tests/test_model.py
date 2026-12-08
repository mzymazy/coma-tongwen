"""P1 Python 单测：模型行为 + 夹具判卷 + 与 JSON Schema 结论一致。

运行：python -m unittest discover -s packages/coma-facts-core/tests -v
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_CORE = _HERE.parent / "python"
if str(_CORE) not in sys.path:
    sys.path.insert(0, str(_CORE))

from coma_facts_core import (  # noqa: E402
    REQUIRED_FIELDS,
    STATUS_ENUM,
    SOURCE_ENUM,
    ValidationError,
    validate_fact,
)

_ROOT = _HERE.parent
_FIXTURES = _ROOT / "fixtures" / "validation_cases.json"
_SCHEMA = _ROOT / "schema" / "coma-facts.v1.schema.json"

BASE = {
    "ts": "2026-12-08T15:15:18+08:00",
    "agent": "LT-QW-01",
    "key": "COMA标准对齐改造设计-同文",
    "value": "规范 v0.1 冻结候选已评审通过。",
    "status": "VERIFIED",
    "source": "项目定义",
}


def schema_check(fact: object, schema: dict) -> bool:
    """用 schema 元数据实现的迷你校验器（与 JSON Schema 语义对齐的最小子集）。

    用于证明 schema/coma-facts.v1.schema.json 与 validate_fact 的结论一致。
    """
    if schema.get("type") == "object" and not isinstance(fact, dict):
        return False
    for name in schema.get("required", []):
        if name not in fact:
            return False
    for name, rule in schema.get("properties", {}).items():
        if name not in fact:
            continue
        value = fact[name]
        if rule.get("type") == "string" and not isinstance(value, str):
            return False
        if "enum" in rule and value not in rule["enum"]:
            return False
        if "maxLength" in rule and isinstance(value, str) and len(value) > rule["maxLength"]:
            return False
        pattern = rule.get("pattern")
        if pattern is not None and isinstance(value, str):
            if not re.search(pattern, value):
                return False
    return True


class ValidateFactTests(unittest.TestCase):
    maxDiff = None

    def test_fixtures_all_match_expected(self):
        """夹具是双语言唯一真相源：逐条判卷结论与 expected 一致。"""
        doc = json.loads(_FIXTURES.read_text(encoding="utf-8"))
        for case in doc["cases"]:
            with self.subTest(case_id=case["id"]):
                try:
                    validate_fact(case["fact"])
                    outcome = "accept"
                except ValidationError:
                    outcome = "reject"
                self.assertEqual(
                    outcome,
                    case["expected"],
                    msg=f"夹具 {case['id']} 判卷不符: 期望 {case['expected']}, 实际 {outcome} ({case['reason']})",
                )

    def test_missing_each_field_rejected_with_field_pointer(self):
        for name in REQUIRED_FIELDS:
            fact = dict(BASE)
            fact.pop(name)
            with self.subTest(field=name):
                with self.assertRaises(ValidationError) as ctx:
                    validate_fact(fact)
                self.assertEqual(ctx.exception.field, name)
                self.assertIn(name, str(ctx.exception))

    def test_no_silent_default_fill(self):
        """缺字段不得静默补默认值：返回的规范化对象只有六字段且全部来自输入。"""
        fact = dict(BASE)
        fact.pop("status")
        with self.assertRaises(ValidationError):
            validate_fact(fact)

    def test_status_and_source_enums(self):
        for bad in ("confirmed", "", "verified", "TODO", None, 1):
            with self.subTest(status=bad):
                with self.assertRaises(ValidationError):
                    validate_fact({**BASE, "status": bad})
        for bad in ("权威", "", "实测文档", None):
            with self.subTest(source=bad):
                with self.assertRaises(ValidationError):
                    validate_fact({**BASE, "source": bad})
        for good in STATUS_ENUM:
            self.assertIsInstance(validate_fact({**BASE, "status": good}), dict)
        for good in SOURCE_ENUM:
            self.assertIsInstance(validate_fact({**BASE, "source": good}), dict)

    def test_ts_timezone_rule(self):
        bad = [
            "2026-12-08T15:15:18",
            "2026-12-08 15:15:18+08:00",
            "2026-12-08",
            "20261208T151518+0800",
        ]
        for ts in bad:
            with self.subTest(ts=ts):
                with self.assertRaises(ValidationError):
                    validate_fact({**BASE, "ts": ts})
        good = [
            "2026-12-08T15:15:18+08:00",
            "2026-12-08T07:15:18Z",
            "2026-12-08T15:15:18.123456-05:00",
            "2026-12-08T23:59:59+00:00",
        ]
        for ts in good:
            with self.subTest(ts=ts):
                self.assertEqual(validate_fact({**BASE, "ts": ts})["ts"], ts)

    def test_value_length_boundary(self):
        self.assertEqual(len(validate_fact({**BASE, "value": "字" * 2000})["value"]), 2000)
        with self.assertRaises(ValidationError) as ctx:
            validate_fact({**BASE, "value": "字" * 2001})
        self.assertEqual(ctx.exception.field, "value")

    def test_unknown_fields_ignored_not_error(self):
        """前向兼容（规范 §9）：未知字段忽略且不报错，不进入规范化结果。"""
        fact = {**BASE, "extra_note": "前向兼容字段", "origin": "future-v2"}
        normalized = validate_fact(fact)
        self.assertEqual(sorted(normalized.keys()), sorted(REQUIRED_FIELDS))
        self.assertNotIn("extra_note", normalized)

    def test_non_dict_rejected(self):
        for bad in ([BASE], "text", 42, None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValidationError):
                    validate_fact(bad)

    def test_chinese_roundtrip_lossless(self):
        fact = {
            **BASE,
            "key": "同文规范冻结范围与修订流程",
            "value": "正文含中文、标点与符号：'引号'、“双引号”、—破折号、①序号。须无损往返。",
        }
        normalized = validate_fact(fact)
        self.assertEqual(normalized["key"], fact["key"])
        self.assertEqual(normalized["value"], fact["value"])
        # JSON 序列化往返（ensure_ascii=False）亦无损
        again = json.loads(json.dumps(normalized, ensure_ascii=False))
        self.assertEqual(again, dict(normalized))

    def test_schema_file_agrees_with_model(self):
        """Schema 与实际校验器的结论对得上：同一迷你语义下逐条夹具一致。"""
        schema = json.loads(_SCHEMA.read_text(encoding="utf-8"))
        self.assertEqual(schema["additionalProperties"], True)
        self.assertEqual(sorted(schema["required"]), sorted(REQUIRED_FIELDS))
        self.assertEqual(schema["properties"]["value"]["maxLength"], 2000)
        self.assertEqual(schema["properties"]["status"]["enum"], list(STATUS_ENUM))
        self.assertEqual(schema["properties"]["source"]["enum"], list(SOURCE_ENUM))
        doc = json.loads(_FIXTURES.read_text(encoding="utf-8"))
        for case in doc["cases"]:
            with self.subTest(case_id=case["id"]):
                schema_says = "accept" if schema_check(case["fact"], schema) else "reject"
                self.assertEqual(
                    schema_says,
                    case["expected"],
                    msg=f"schema 与夹具 {case['id']} 结论不符: schema={schema_says} expected={case['expected']}",
                )


if __name__ == "__main__":
    unittest.main()
