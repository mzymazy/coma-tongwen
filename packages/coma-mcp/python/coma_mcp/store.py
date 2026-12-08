"""只读事实视图：从 facts.ndjson 构建索引、单条读取、花名册。

硬规则（来自 specs §10.1 与 CON-LAY）：
    L0 工作记忆与 L1 私有偏好 **MUST NOT** 进入共享视图与派生索引。
    本模块对带 `layer` 且值为 L0/L1 的记录直接跳过，并计数以便审计；
    无 `layer` 字段的记录按 L2 处理（v0.1 六字段 schema 未含该字段）。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

EXCLUDED_LAYERS = ("L0", "L1")


class FactStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._records: list[dict] | None = None
        self._excluded = 0

    # ---- 载入 ----
    def _load(self) -> list[dict]:
        recs: list[dict] = []
        excluded = 0
        if not self.path.exists():
            self._records, self._excluded = recs, excluded
            return recs
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if rec.get("layer") in EXCLUDED_LAYERS:
                excluded += 1
                continue
            recs.append(rec)
        self._records, self._excluded = recs, excluded
        return recs

    def records(self) -> list[dict]:
        if self._records is None:
            self._load()
        assert self._records is not None
        return self._records

    @property
    def excluded_count(self) -> int:
        self.records()
        return self._excluded

    # ---- 读 ----
    def by_status(self, status: str | None = None) -> list[dict]:
        recs = self.records()
        if status is None:
            return recs
        return [r for r in recs if r.get("status") == status]

    def latest(self, key: str) -> dict | None:
        """只追加库：同一 key 以最后一条为准。"""
        hit = None
        for rec in self.records():
            if rec.get("key") == key:
                hit = rec
        return hit

    def history(self, key: str) -> list[dict]:
        return [r for r in self.records() if r.get("key") == key]

    def keys(self) -> list[str]:
        seen: dict[str, None] = {}
        for rec in self.records():
            if "key" in rec:
                seen.setdefault(rec["key"], None)
        return list(seen)

    def roster(self) -> list[dict]:
        table: dict[str, dict[str, Any]] = {}
        for rec in self.records():
            agent = rec.get("agent") or "?"
            row = table.setdefault(agent, {"agent": agent, "count": 0, "first_ts": rec.get("ts"), "last_ts": rec.get("ts")})
            row["count"] += 1
            ts = rec.get("ts")
            if ts:
                if row["first_ts"] is None or ts < row["first_ts"]:
                    row["first_ts"] = ts
                if row["last_ts"] is None or ts > row["last_ts"]:
                    row["last_ts"] = ts
        return [table[k] for k in sorted(table)]

    def summary(self) -> dict:
        recs = self.records()
        return {
            "count": len(recs),
            "keys": len(self.keys()),
            "agents": len(self.roster()),
            "excluded_l0_l1": self._excluded,
        }
