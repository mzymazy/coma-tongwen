/**
 * P8 判卷器独立参考实现（Node 侧）——R1 §3.3 反作弊条款的执行体。
 *
 * 与 ref_impl.py 是同一规范定义（specs/coma-facts-v1.md §2.1）的两份独立实现：
 * 一份 Python、一份 JavaScript，互不为对方生成期望值，双语言输出须逐字节一致
 * （CON-FMT-08/09/10 的 diff=0 判据）。不得 import 被测实现之外还须注意：
 * 本文件**不 import** packages/coma-facts-core 的任何模块（validateFact 由
 * node_probe.mts 按 COMA_TARGET_TS_IMPL 单独加载，与判卷器参考实现分离）。
 *
 * 只依赖 node: 内建模块。
 */

import { createHash } from "node:crypto";

/**
 * 码点计数（§2.1.2）：Array.from 按码点迭代（规范钦点口径），
 * 不得用 s.length（UTF-16 码元数，一个 emoji 算 2）。
 */
export function countCodePoints(s) {
  return Array.from(s).length;
}

/** 按码点逐位比较（键排序用）：不能用默认 sort（UTF-16 码元序，非 BMP 会排错位）。 */
export function cmpCodePoints(a, b) {
  const pa = Array.from(a);
  const pb = Array.from(b);
  const n = Math.min(pa.length, pb.length);
  for (let i = 0; i < n; i++) {
    const ca = pa[i].codePointAt(0);
    const cb = pb[i].codePointAt(0);
    if (ca !== cb) return ca < cb ? -1 : 1;
  }
  return pa.length - pb.length;
}

function stringifyValue(v) {
  if (v === null) return "null";
  if (typeof v === "boolean") return v ? "true" : "false";
  if (typeof v === "number") {
    if (!Number.isFinite(v)) {
      throw new TypeError("canonical JSON 不接受非有限数字（NaN/Infinity）");
    }
    return JSON.stringify(v);
  }
  if (typeof v === "string") return JSON.stringify(v);
  if (Array.isArray(v)) {
    return "[" + v.map((x) => stringifyValue(x)).join(",") + "]";
  }
  if (typeof v === "object") {
    const keys = Object.keys(v)
      .filter((k) => v[k] !== undefined)
      .sort(cmpCodePoints);
    return "{" + keys.map((k) => JSON.stringify(k) + ":" + stringifyValue(v[k])).join(",") + "}";
  }
  throw new TypeError("无法 canonical 序列化的类型: " + typeof v);
}

/**
 * canonical JSON 序列化（§2.1.3 六条）为字符串（UTF-8 字节由调用方/Buffer 承载）：
 * 1. UTF-8、无 BOM；2. 键按码点升序（cmpCodePoints）；3. 紧凑无空白；
 * 4. 非 ASCII 不转义（JSON.stringify 默认即不转义非 ASCII）；
 * 5. 数字不改写（NaN/Infinity 拒绝）；6. 无末尾换行。
 */
export function canonicalJsonStringify(value) {
  return stringifyValue(value);
}

/** canonical 序列化为字节 Buffer（与 ref_impl.py 的 canonical_json_bytes 对拍口径）。 */
export function canonicalJsonBytes(value) {
  return Buffer.from(stringifyValue(value), "utf8");
}

/** 换行归一化为 LF（§2.1.1-3）：CRLF 与孤立 CR 均归一为 LF。 */
export function normalizeToLf(s) {
  return s.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
}

/** SHA256 摘要（§2.1.4-1）。 */
export function sha256Hex(data) {
  return createHash("sha256").update(data).digest("hex");
}
