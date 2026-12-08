/**
 * P8 Node 侧判卷驱动：把 stdin 的 JSON payload 按 mode 执行，stdout 输出 JSON 结果。
 *
 * 用法（python 侧测试经 subprocess 调用）：
 *   echo '{"value": ...}' | node node_probe.mts length
 *   echo '{"fact": ...}'  | node node_probe.mts validate
 *   echo '{"value": ...}' | node node_probe.mts serialize
 *   echo '{"value": ...}' | node node_probe.mts normalize
 *
 * mode 语义：
 *   length    —— 判卷器码点计数（ref_impl.mjs，Array.from 口径），附 utf16Units 供诊断
 *   validate  —— **被测实现**的长度判定（validateFact；被测路径，非期望值来源）
 *   serialize —— 判卷器 canonical 序列化（ref_impl.mjs），字节以 base64 回传
 *   normalize —— 判卷器 LF 归一化（ref_impl.mjs），字节以 base64 回传
 *
 * 被测 TS 实现路径由环境变量 COMA_TARGET_TS_IMPL 覆盖（相对本文件或绝对路径），
 * 默认 ../packages/coma-facts-core/ts/coma-facts-core.mts。
 * stdout 一律 JSON；字节字段（base64/bytes/sha256）保证逐字节精确，不受管道编码影响。
 */

import { canonicalJsonBytes, countCodePoints, normalizeToLf, sha256Hex } from "./ref_impl.mjs";

const mode = process.argv[2];
if (!["length", "validate", "serialize", "normalize"].includes(mode)) {
  process.stderr.write(`未知 mode: ${mode}\n`);
  process.exit(2);
}

let input = "";
for await (const chunk of process.stdin) {
  input += chunk;
}
const payload = JSON.parse(input);

const tsImplPath =
  process.env.COMA_TARGET_TS_IMPL ?? "../packages/coma-facts-core/ts/coma-facts-core.mts";

let out;
if (mode === "length") {
  const value = String(payload.value);
  out = { mode, codePoints: countCodePoints(value), utf16Units: value.length };
} else if (mode === "validate") {
  const { validateFact } = await import(tsImplPath);
  try {
    const fact = validateFact(payload.fact);
    out = { mode, accepted: true, normalized: fact };
  } catch (e) {
    out = {
      mode,
      accepted: false,
      field: e && typeof e.field !== "undefined" ? e.field : null,
      error: String(e && e.message ? e.message : e),
    };
  }
} else if (mode === "serialize") {
  const buf = canonicalJsonBytes(payload.value);
  out = { mode, base64: buf.toString("base64"), bytes: buf.length, sha256: sha256Hex(buf) };
} else {
  const buf = Buffer.from(normalizeToLf(String(payload.value)), "utf8");
  out = { mode, base64: buf.toString("base64"), bytes: buf.length };
}

process.stdout.write(JSON.stringify(out));
