/**
 * P1 命令行判卷器（TypeScript 侧）。
 *
 * 读 ../fixtures/validation_cases.json（与 python/cli.py 共用同一真相源），
 * 对每条输出一行 `<id> <accept|reject>`，顺序与夹具一致。
 * 输出必须与 Python 侧逐字节一致。
 *
 * 用法：node packages/coma-facts-core/ts/cli.mts
 */

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

import { ValidationError, validateFact } from "./coma-facts-core.mts";

const here = dirname(fileURLToPath(import.meta.url));
const fixturesPath = join(here, "..", "fixtures", "validation_cases.json");

const doc = JSON.parse(readFileSync(fixturesPath, "utf-8")) as {
  cases: Array<{ id: string; fact: unknown }>;
};

for (const c of doc.cases) {
  let outcome: string;
  try {
    validateFact(c.fact);
    outcome = "accept";
  } catch (err) {
    if (err instanceof ValidationError) {
      outcome = "reject";
    } else {
      throw err;
    }
  }
  console.log(`${c.id} ${outcome}`);
}
