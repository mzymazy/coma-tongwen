"""coma-facts-core P1 数据内核：Fact 六字段模型与校验。

依据 specs/coma-facts-v1.md v0.1（冻结候选）§2。
无 IO、无网络、无鉴权——内核不知道 HTTP 存在。

校验规则严格对齐任务书 3.2 表格（即规范 §2）：
- 六字段任一缺失 → 拒绝（不静默补默认值）
- status ∉ {VERIFIED, TODO_VERIFY, STALE} → 拒绝
- source ∉ {实测, 文档, 推测, 项目定义} → 拒绝
- ts 不带时区偏移 → 拒绝（Z / ±HH:MM 通过）
- value 长度 > 2000 → 拒绝
- 规范外未知字段 → 忽略并正常处理，不报错（前向兼容，规范 §9）
- 中文 key 与非 ASCII 正文往返无损

范围外（不在 P1）：key 占位词禁用（P3 治理层）、agent 盖章（P2）。
"""

from __future__ import annotations

import re
from typing import TypedDict

#: 导出格式标识（规范 §7）
FORMAT_ID = "coma-facts.v1"

#: 六个必填字段（规范 §2）
REQUIRED_FIELDS = ("ts", "agent", "key", "value", "status", "source")

#: status 三态枚举（规范 §2/§6）
STATUS_ENUM = ("VERIFIED", "TODO_VERIFY", "STALE")

#: source 四类枚举（规范 §2）
SOURCE_ENUM = ("实测", "文档", "推测", "项目定义")

#: value 长度上限（规范 §2）
VALUE_MAX_LENGTH = 2000

#: ts 必须带时区偏移；与 schema/coma-facts.v1.schema.json 的 pattern 同一判据
TS_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$"

_TS_RE = re.compile(TS_PATTERN)


class Fact(TypedDict):
    """一条 coma-facts.v1 事实：六字段结构（规范 §2）。"""

    ts: str
    agent: str
    key: str
    value: str
    status: str
    source: str


class ValidationError(ValueError):
    """一条事实不满足 coma-facts.v1 时抛出。

    message: 人读的失败原因；field: 出错字段名（整体结构错误时为 None）。
    """

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.field = field


def validate_fact(fact: object) -> Fact:
    """校验一条事实。

    通过：返回仅含六字段、按固定键序排列的规范化 Fact（规范外未知字段被忽略）。
    失败：抛 ValidationError，绝不静默补默认值。
    """
    if not isinstance(fact, dict):
        raise ValidationError("fact 必须是对象(dict)", field=None)

    for name in REQUIRED_FIELDS:
        if name not in fact or fact[name] is None:
            raise ValidationError(f"缺少必填字段: {name}", field=name)

    for name in REQUIRED_FIELDS:
        if not isinstance(fact[name], str):
            raise ValidationError(f"字段 {name} 必须是字符串", field=name)

    if not _TS_RE.match(fact["ts"]):
        raise ValidationError(
            "ts 必须是 ISO 8601 且带时区偏移(如 +08:00 或 Z)", field="ts"
        )

    # R1 §2.1.1：换行归一为 LF（CRLF 与孤立 CR → LF）；§2.1.2：按 Unicode 码点计长
    normalized_value = fact["value"].replace("\r\n", "\n").replace("\r", "\n")
    value_len = sum(1 for _ in normalized_value)
    if value_len > VALUE_MAX_LENGTH:
        raise ValidationError(
            f"value 长度 {value_len} 码点超过上限 {VALUE_MAX_LENGTH}", field="value"
        )

    if fact["status"] not in STATUS_ENUM:
        raise ValidationError(
            f"status 必须是 {STATUS_ENUM} 之一, 实际: {fact['status']!r}", field="status"
        )

    if fact["source"] not in SOURCE_ENUM:
        raise ValidationError(
            f"source 必须是 {SOURCE_ENUM} 之一, 实际: {fact['source']!r}", field="source"
        )

    return Fact(
        ts=fact["ts"],
        agent=fact["agent"],
        key=fact["key"],
        value=normalized_value,
        status=fact["status"],
        source=fact["source"],
    )
