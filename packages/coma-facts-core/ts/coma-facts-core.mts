/**
 * coma-facts-core P1 数据内核（TypeScript 侧）。
 *
 * 依据 specs/coma-facts-v1.md v0.1（冻结候选）§2；与 python/coma_facts_core/model.py
 * 行为逐条一致（同一份 fixtures/validation_cases.json 判卷）。
 * 纯 .mts、零依赖（node: 前缀内建模块除外），不做 IO。
 */

export const FORMAT_ID = "coma-facts.v1";

/** 六个必填字段（规范 §2） */
export const REQUIRED_FIELDS = ["ts", "agent", "key", "value", "status", "source"] as const;

/** status 三态枚举（规范 §2/§6） */
export const STATUS_ENUM = ["VERIFIED", "TODO_VERIFY", "STALE"] as const;

/** source 四类枚举（规范 §2） */
export const SOURCE_ENUM = ["实测", "文档", "推测", "项目定义"] as const;

/** value 长度上限（规范 §2） */
export const VALUE_MAX_LENGTH = 2000;

/** ts 必须带时区偏移；与 schema/coma-facts.v1.schema.json 的 pattern 同一判据 */
export const TS_PATTERN = "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(\\.\\d+)?(Z|[+-]\\d{2}:\\d{2})$";

const TS_RE = new RegExp(TS_PATTERN);

export interface Fact {
  ts: string;
  agent: string;
  key: string;
  value: string;
  status: string;
  source: string;
}

export class ValidationError extends Error {
  readonly field: string | undefined;

  constructor(message: string, field?: string) {
    super(message);
    this.name = "ValidationError";
    this.field = field;
  }
}

export function validateFact(input: unknown): Fact {
  if (typeof input !== "object" || input === null || Array.isArray(input)) {
    throw new ValidationError("fact 必须是对象(dict)");
  }
  const fact = input as Record<string, unknown>;

  for (const name of REQUIRED_FIELDS) {
    if (!(name in fact) || fact[name] === null || fact[name] === undefined) {
      throw new ValidationError(`缺少必填字段: ${name}`, name);
    }
  }
  for (const name of REQUIRED_FIELDS) {
    if (typeof fact[name] !== "string") {
      throw new ValidationError(`字段 ${name} 必须是字符串`, name);
    }
  }

  const ts = fact.ts as string;
  if (!TS_RE.test(ts)) {
    throw new ValidationError("ts 必须是 ISO 8601 且带时区偏移(如 +08:00 或 Z)", "ts");
  }

  // R1 §2.1.1：换行归一为 LF（CRLF 与孤立 CR → LF）；§2.1.2：按 Unicode 码点计长
  const rawValue = fact.value as string;
  const value = rawValue.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  const codePoints = Array.from(value).length;  // 不得用 .length（UTF-16 码元数）
  if (codePoints > VALUE_MAX_LENGTH) {
    throw new ValidationError(
      `value 长度 ${codePoints} 码点超过上限 ${VALUE_MAX_LENGTH}`,
      "value",
    );
  }

  const status = fact.status as string;
  if (!(STATUS_ENUM as readonly string[]).includes(status)) {
    throw new ValidationError(
      `status 必须是 ${STATUS_ENUM.join("/")} 之一, 实际: ${JSON.stringify(status)}`,
      "status",
    );
  }

  const source = fact.source as string;
  if (!(SOURCE_ENUM as readonly string[]).includes(source)) {
    throw new ValidationError(
      `source 必须是 ${SOURCE_ENUM.join("/")} 之一, 实际: ${JSON.stringify(source)}`,
      "source",
    );
  }

  return {
    ts,
    agent: fact.agent as string,
    key: fact.key as string,
    value,
    status,
    source,
  };
}
