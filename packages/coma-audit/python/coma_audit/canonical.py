# -*- coding: utf-8 -*-
"""canonical JSON 序列化（TW-SEC-002 W1 离线原型）。

对应设计稿 audit-trail-design-v0.1.md §2.1：
    entry_hash = H(V || prev_hash)
其中 V 先做 canonical JSON 序列化，以消除字段序歧义。

规范化规则：
- 字典键按 Unicode 码点升序排列（递归，嵌套 dict 同样排序）
- 分隔符 "," 与 ":"，不加任何空格
- ensure_ascii=False，中文等非 ASCII 字符原样保留（不做 u 转义）
- 不允许 NaN / Infinity（allow_nan=False，出现即抛 ValueError）

输出为 str；哈希前统一 .encode("utf-8")。
"""

import json

__all__ = ["canonical_json"]


def canonical_json(value) -> str:
    """把任意 JSON 值序列化为规范形式字符串。

    语义相同的内容无论 dict 键顺序如何，输出总是逐字节一致。
    """
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )
