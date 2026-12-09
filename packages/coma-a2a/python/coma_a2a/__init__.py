"""coma-a2a：coma-facts 的 A2A v1.0 只读适配器（P5 参考实现）。

边界（与设计稿 C 层一致）：
    * 只读：没有任何方法能写入事实库；
    * 只做 A2A 的只读子集：Agent Card + `message/send`（查询类）+ `tasks/get`；
    * 不实现 `message/stream`、`tasks/cancel`、push notification——如实返回错误码，不假装支持。
"""

__version__ = "0.1.0"

__all__ = ["__version__"]
