/**
 * P1 TypeScript 单测（node:test，零依赖，类型剥离直接跑）。
 *
 * 运行：node --test packages/coma-facts-core/tests/model.test.mts
 *   或：node packages/coma-facts-core/tests/model.test.mts
 * 与 python 侧 test_model.py 共用同一份 ../fixtures/validation_cases.json。
 */

import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import {
  REQUIRED_FIELDS,
  STATUS_ENUM,
  SOURCE_ENUM,
  VALUE_MAX_LENGTH,
  ValidationError,
  validateFact,
} from "../ts/coma-facts-core.mts";

const here = dirname(fileURLToPath(import.meta.url));
const doc = JSON.parse(
  readFileSync(join(here, "..", "fixtures", "validation_cases.json"), "utf-8"),
) as { cases: Array<{ id: string; fact: unknown; expected: string }> };

const BASE: Record<string, unknown> = {
  ts: "2026-12-08T15:15:18+08:00",
  agent: "LT-QW-01",
  key: "COMA标准对齐改造设计-同文",
  value: "规范 v0.1 冻结候选已评审通过。",
  status: "VERIFIED",
  source: "项目定义",
};

function judge(fact: unknown): string {
  try {
    validateFact(fact);
    return "accept";
  } catch (err) {
    if (err instanceof ValidationError) {
      return "reject";
    }
    throw err;
  }
}

test("夹具逐条判卷与 expected 一致（双语言唯一真相源）", () => {
  for (const c of doc.cases) {
    assert.equal(judge(c.fact), c.expected, `夹具 ${c.id} 判卷不符: ${c.reason}`);
  }
});

test("缺任一必填字段逐一拒绝，field 指针指明字段", () => {
  for (const name of REQUIRED_FIELDS) {
    const fact: Record<string, unknown> = { ...BASE };
    delete fact[name];
    assert.throws(
      () => validateFact(fact),
      (err: unknown) => err instanceof ValidationError && err.field === name,
      `缺字段 ${name} 应抛 ValidationError(field=${name})`,
    );
  }
});

test("status 枚举外取值拒绝（含空串）", () => {
  for (const bad of ["confirmed", "", "verified", "TODO"]) {
    assert.throws(() => validateFact({ ...BASE, status: bad }), ValidationError);
  }
  for (const good of STATUS_ENUM) {
    assert.equal(validateFact({ ...BASE, status: good }).status, good);
  }
});

test("source 枚举外取值拒绝", () => {
  for (const bad of ["权威", "", "实测文档"]) {
    assert.throws(() => validateFact({ ...BASE, source: bad }), ValidationError);
  }
  for (const good of SOURCE_ENUM) {
    assert.equal(validateFact({ ...BASE, source: good }).source, good);
  }
});

test("ts 必须带时区偏移", () => {
  for (const bad of [
    "2026-12-08T15:15:18",
    "2026-12-08 15:15:18+08:00",
    "2026-12-08",
  ]) {
    assert.throws(() => validateFact({ ...BASE, ts: bad }), ValidationError);
  }
  for (const good of [
    "2026-12-08T15:15:18+08:00",
    "2026-12-08T07:15:18Z",
    "2026-12-08T15:15:18.123456-05:00",
  ]) {
    assert.equal(validateFact({ ...BASE, ts: good }).ts, good);
  }
});

test("value 长度边界：2000 通过，2001 拒绝", () => {
  const ok = validateFact({ ...BASE, value: "字".repeat(VALUE_MAX_LENGTH) });
  assert.equal(ok.value.length, VALUE_MAX_LENGTH);
  assert.throws(
    () => validateFact({ ...BASE, value: "字".repeat(VALUE_MAX_LENGTH + 1) }),
    (err: unknown) => err instanceof ValidationError && err.field === "value",
  );
});

test("未知字段被忽略且不报错（前向兼容 §9）", () => {
  const normalized = validateFact({ ...BASE, extra_note: "前向兼容字段", origin: 1 });
  assert.deepEqual(Object.keys(normalized).sort(), [...REQUIRED_FIELDS].sort());
  assert.equal("extra_note" in normalized, false);
});

test("非对象输入拒绝", () => {
  for (const bad of [[BASE], "text", 42, null]) {
    assert.throws(() => validateFact(bad), ValidationError);
  }
});

test("中文 key 与非 ASCII 正文往返无损", () => {
  const fact = {
    ...BASE,
    key: "同文规范冻结范围与修订流程",
    value: "正文含中文、标点与符号：'引号'、“双引号”、—破折号、①序号。须无损往返。",
  } as Record<string, string>;
  const normalized = validateFact(fact);
  assert.equal(normalized.key, fact.key);
  assert.equal(normalized.value, fact.value);
  const again = JSON.parse(JSON.stringify(normalized)) as typeof fact;
  assert.deepEqual(again, fact);
});

test("夹具 accept 例的规范化输出只含六字段", () => {
  for (const c of doc.cases) {
    if (c.expected === "accept") {
      const normalized = validateFact(c.fact);
      assert.deepEqual(Object.keys(normalized).sort(), [...REQUIRED_FIELDS].sort());
    }
  }
});
