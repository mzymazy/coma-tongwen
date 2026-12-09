"""只读事实视图（本包自带实现，与 coma-mcp 的同类模块互为交叉验证）。

为什么不直接 import coma-mcp？两个参考实现若共用同一份读取代码，
"两个包都通过"就退化成"一份代码跑了两遍"，L0/L1 零泄漏这类条款得不到独立验证。
因此这里按同一规则重写一遍，并在测试中断言两者可见集合逐条相等：
**规则相同、实现独立**，任一侧走偏都会被交叉断言抓住。

规则（specs §10.1 / CON-LAY）：带 `layer` 且值为 L0/L1 的记录直接跳过并计数。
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

    def _load(self) -> list[dict]:
        recs: list[dict] = []
        excluded = 0
        if self.path.exists():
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

    def latest(self, key: str) -> dict | None:
        hit = None
        for rec in self.records():
            if rec.get("key") == key:
                hit = rec
        return hit

    def search(self, keyword: str, limit: int = 10) -> list[dict]:
        hits: list[dict] = []
        for rec in self.records():
            hay = " ".join(str(rec.get(f, "")) for f in ("key", "value", "agent", "source", "status"))
            if keyword in hay:
                hits.append(rec)
            if len(hits) >= limit:
                break
        return hits

    def roster(self) -> list[dict]:
        table: dict[str, dict[str, Any]] = {}
        for rec in self.records():
            agent = rec.get("agent") or "?"
            row = table.setdefault(agent, {"agent": agent, "count": 0, "first_ts": rec.get("ts"),
                                           "last_ts": rec.get("ts")})
            row["count"] += 1
            ts = rec.get("ts")
            if ts:
                if row["first_ts"] is None or ts < row["first_ts"]:
                    row["first_ts"] = ts
                if row["last_ts"] is None or ts > row["last_ts"]:
                    row["last_ts"] = ts
        return [table[k] for k in sorted(table)]

    def summary(self) -> dict:
        return {
            "count": len(self.records()),
            "agents": len(self.roster()),
            "excluded_l0_l1": self.excluded_count,
        }
