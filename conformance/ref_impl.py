"""P8 判卷器独立参考实现（R1 §3.3 反作弊条款的执行体）。

用途：CON-FMT-08/09/10 与 CON-EXP-08 的**期望值**一律从本模块计算。

硬约束（反作弊）：本模块**不得 import 被测实现**（packages/coma-facts-core 下的
任何模块，含 coma_facts_core）。若期望值由被测实现算出，测试即自我实现、
恒真通过——判据与被审方同源，等于没有判据（CON-STM-02 同源教训）。
grep -rn "coma_facts_core" conformance/ref_impl.py 必须 0 命中。

实现 specs/coma-facts-v1.md §2.1 基线（全部只依赖 Python 标准库）：
- §2.1.2 码点计数：count_code_points
- §2.1.3 canonical JSON 六条：canonical_json_bytes
- §2.1.1 LF 归一化：normalize_to_lf
- §2.1.4 SHA256：sha256_hex / facts_digest（exported_at 不参与）

第三方可独立复算：canonical_json_bytes 等价于
json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
allow_nan=False).encode("utf-8")——任何实现方用同参数标准库即可对拍。
"""

from __future__ import annotations

import hashlib
import json

#: 紧凑分隔符（§2.1.3-3："," / ":" 后无空白）
_COMPACT_SEPARATORS = (",", ":")


def count_code_points(text: str) -> int:
    """按 Unicode 码点计数（§2.1.2）。

    实现为逐码点迭代（与 len() 不同代码路径），避免与被测实现共用同一函数体；
    Python 的 str 迭代天然按码点推进，非 BMP 字符（emoji、生僻字）算 1。
    """
    return sum(1 for _ in text)


def canonical_json_bytes(value: object) -> bytes:
    """canonical JSON 序列化（§2.1.3 六条）为 UTF-8 字节。

    1. UTF-8、无 BOM：str.encode("utf-8") 不产生 BOM；
    2. 键按码点升序：sort_keys=True（Python 字符串比较即按码点）；
    3. 紧凑无空白：separators=(",", ":")，无缩进；
    4. 非 ASCII 不转义：ensure_ascii=False；
    5. 数字不改写：json.dumps 默认 repr（1.0 保持 "1.0"）；NaN/Infinity 拒绝；
    6. 无末尾换行：dumps 不追加任何换行。
    """
    text = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=_COMPACT_SEPARATORS,
        allow_nan=False,
    )
    return text.encode("utf-8")


def normalize_to_lf(text: str) -> str:
    """换行归一化为 LF（§2.1.1-3）：CRLF 与孤立 CR 均归一为 LF。"""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def sha256_hex(data: bytes) -> str:
    """SHA256 摘要（§2.1.4-1：对外证据一律 SHA256，禁止不标注算法）。"""
    return hashlib.sha256(data).hexdigest()


def facts_digest(doc: dict) -> tuple[bytes, str]:
    """导出件参与哈希的部分（§2.1.4-3）。

    只覆盖 facts 数组的 canonical 序列化；exported_at 不参与（该字段每次导出
    必然变化，计入则导出件哈希不可复现）。返回 (canonical 字节, SHA256 hex)。
    """
    data = canonical_json_bytes(doc["facts"])
    return data, sha256_hex(data)
