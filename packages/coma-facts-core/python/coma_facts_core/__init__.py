"""coma-facts-core：coma-facts.v1 事实格式的 Python 参考实现（P1 数据内核）。"""

from .model import (
    FORMAT_ID,
    REQUIRED_FIELDS,
    SOURCE_ENUM,
    STATUS_ENUM,
    TS_PATTERN,
    VALUE_MAX_LENGTH,
    Fact,
    ValidationError,
    validate_fact,
)

__all__ = [
    "FORMAT_ID",
    "REQUIRED_FIELDS",
    "STATUS_ENUM",
    "SOURCE_ENUM",
    "VALUE_MAX_LENGTH",
    "TS_PATTERN",
    "Fact",
    "ValidationError",
    "validate_fact",
]

__version__ = "0.1.0"
