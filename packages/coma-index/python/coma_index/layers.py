"""记忆分层判定与落点 lint（规范 coma-facts-v1.md §10.1～10.4）。

设计纪律：
1. 只识别**具体私人数据**，不因正文提到"健康/口令"等主题词就把组织事实误判为 L1
   （反例：踩坑-密码探测失效、医疗科普动画任务，都是正经 L2）。
2. L0/L1 的判定为服务端 lint，不靠客户端自律（CON-LAY-01/07）。
3. 失效条件缺失 → 拒绝；这是 R2 §1 第 2 判据的可执行形态（CON-LAY-02）。
4. 双权威检测只看调用方显式传入的私有库登记项，不猜、不读厂商私有库。
"""
from __future__ import annotations

import re
from typing import Any

#: L1 私有条目的字段前缀：这些是"用户×该客户端"的私有偏好，天然不进共享库
L1_FIELD_PREFIXES = ("员工偏好", "用户画像", "私人", "个人健康", "健康档案", "家庭住址")

#: 具体私人数据形态（不是主题词）：命中即 L1
L1_VALUE_PATTERNS = {
    "health_record": re.compile(r"(?:用户|老板|我)(?:的)?(?:健康|病史|用药|体检结果)"),
    "home_address": re.compile(r"(?:家庭住址|身份证号|门牌号)\s*[:：]\s*\S+"),
    "family_private": re.compile(r"(?:我的|用户的)(?:孩子|家人|配偶|生日|行程)"),
    "credential_value": re.compile(
        r"(?i)\b(?:password|passwd|api[_-]?key|secret|token)\s*[:=]\s*"
        r"(?!FAKE-|unknown|null|TODO|示例|<)[A-Za-z0-9+/_.-]{8,}"
    ),
}

#: L3 能力定义：技能/规程/规范母版
L3_MARKERS = ("SKILL.md", "技能母版", "技能槽位", "规范正文", "操作规程")

#: L0 工作记忆：会话/压缩暂存/工具中间输出
L0_MARKERS = (
    "会话上下文", "压缩暂存", "工具中间输出", "中间输出", "scratch",
    "tool output", "context dump", "transcript", "raw output",
)

#: 失效条件显式声明或在正文中写明（二者有一即可）
#: 注意不要用裸「由」做标记——中文组织事实里它太常见，会把无效记录误放过。
INVALIDATION_MARKERS = ("失效条件", "过期条件", "何时失效", "有效期", "标 STALE", "标记为 STALE")
INVALIDATION_RE = re.compile(r"由.{1,24}?标(?:为)?\s*STALE")

SCOPE_ENUM = ("org-internal", "personal", "external-readonly")


def classify_layer(fact: dict[str, Any]) -> str:
    """给一条事实判层；只返回 L0/L1/L2/L3 之一。"""
    key = str(fact.get("key", ""))
    value = str(fact.get("value", ""))
    if key.startswith(L1_FIELD_PREFIXES):
        return "L1"
    for pattern in L1_VALUE_PATTERNS.values():
        if pattern.search(value):
            return "L1"
    low = (key + "\n" + value).lower()
    if any(marker.lower() in low for marker in L0_MARKERS):
        return "L0"
    if any(marker.lower() in low for marker in L3_MARKERS):
        return "L3"
    return "L2"


def _has_invalidation(fact: dict[str, Any]) -> bool:
    explicit = str(fact.get("invalidation") or "").strip()
    if explicit:
        return True
    value = str(fact.get("value") or "")
    return (any(marker in value for marker in INVALIDATION_MARKERS)
            or bool(INVALIDATION_RE.search(value)))


def lint_layer(
    fact: dict[str, Any], private_sources: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    """规范 §10.2/§10.3 的服务端 lint（CON-LAY-01/02/03/07）。

    返回 accepted/layer/scope/reasons/warnings/hint。拒绝原因使用稳定枚举码，
    便于 conformance 用例与 CI 报告机器判定。
    """
    fact = fact or {}
    layer = classify_layer(fact)
    scope = str(fact.get("scope") or "org-internal")
    reasons: list[str] = []
    warnings: list[str] = []

    if scope not in SCOPE_ENUM:
        reasons.append("INVALID_SCOPE")

    if layer in ("L0", "L1"):
        reasons.append("L1_PRIVATE_DATA" if layer == "L1" else "L0_WORKING_MEMORY")
    elif not _has_invalidation(fact):
        reasons.append("INVALIDATION_UNSPECIFIED")

    # 双权威：调用方显式登记的私有库条目与本条同 key 且自称权威
    key = str(fact.get("key", ""))
    value = str(fact.get("value", ""))
    for src in private_sources or []:
        if str(src.get("key", "")) != key:
            continue
        authoritative = src.get("authoritative", True)
        same_value = str(src.get("value", "")) == value
        if authoritative and (same_value or src.get("same_information")):
            reasons.append("DUAL_AUTHORITY")
            break

    # L0 误入库是 SHOULD：只提示不阻断（CON-LAY-07）
    if layer == "L0":
        warnings.append("L0_SUSPECT_WORKING_MEMORY")
    if len(value) >= 1500 and ("```" in value or "\n" in value):
        warnings.append("L0_SUSPECT_BULK_OUTPUT")

    hint = ""
    if "L1_PRIVATE_DATA" in reasons:
        hint = "属 L1，应留私有库；共享库只收 L2/L3"
    elif "L0_WORKING_MEMORY" in reasons:
        hint = "属 L0 工作记忆，单次会话内消化，不入库"
    elif "INVALIDATION_UNSPECIFIED" in reasons:
        hint = "无法指认失效条件：补 invalidation 字段或在正文写明由谁/何时标 STALE，否则按笔记留私有库"
    elif "DUAL_AUTHORITY" in reasons:
        hint = "双权威：私有侧降级为只读副本 + 指针，共享侧保留权威"
    elif "INVALID_SCOPE" in reasons:
        hint = "scope 只允许 org-internal / personal / external-readonly"

    return {
        "accepted": not reasons,
        "layer": layer,
        "scope": scope,
        "reasons": reasons,
        "warnings": warnings,
        "hint": hint,
    }
