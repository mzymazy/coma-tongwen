"""coma-index：P10 只读派生索引与记忆分层 lint（规范 §10）。

依赖方向：coma-index -> coma-facts-core(P1) -> 无。
无网络、无写入口、不搬正文；索引只登记 L2/L3 的八字段元数据与指针。
"""

from .index import INDEX_FIELDS, build_index, search, verify_pointer
from .layers import classify_layer, lint_layer

__all__ = [
    "INDEX_FIELDS",
    "build_index",
    "search",
    "verify_pointer",
    "classify_layer",
    "lint_layer",
]

__version__ = "0.1.0"
