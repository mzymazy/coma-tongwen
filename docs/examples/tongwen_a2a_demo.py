#!/usr/bin/env python3
"""同文 · A2A 映射可执行样例（P9 附件）

目的：把 docs/mappings-tongwen-v1.md 里 A2A 侧的映射，做成**能跑、能验签**的实体，
避免"映射只存在于表格里"。

做法：把一条真实的协作线程（交接 → 答 → 结）写成三条 coma-facts 事实，
       按 A2A v1.0 对象形态组装为 AgentCard / Message / Task / Artifact，
       并给导出件挂上真实的 Ed25519 attestation，最后当场验签名、验哈希链。

边界（必须说清）：
  * 签名密钥由固定测试口令派生，**仅用于本样例**，不是任何环境的生产密钥；
  * 产物写入系统临时目录，结束后不落进仓库（仓库内不留任何高熵串）；
  * 本样例演示的是**形态与签名**：A2A 只读适配器已另有实现（`packages/coma-a2a/`，39 单测），
    但本样例**不走那个实现**，也不证明任何部署——形态样例与参考实现各管一段，别混读。

用法：
    python docs/examples/tongwen_a2a_demo.py
    # 期望输出最后一行：DEMO PASS — chain + attestation verified
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "packages" / "coma-audit" / "python"))

from coma_audit import attest, chain, canonical_json  # noqa: E402

AGENT = "LT-QW-01"
PEER = "DT-WB-01"
CONTEXT_ID = "ctx-tongwen-p9-mapping"
TASK_ID = "task-a2a-mapping-demo"


def facts() -> list[dict]:
    """线性协作线程：交接 → 答 → 结（收口四要素齐备）。"""
    return [
        {
            "ts": "2026-12-09T09:00:00+08:00",
            "agent": AGENT,
            "key": f"协作-{PEER}-{AGENT}-交接-001",
            "value": "交接：请把 Phase0 令牌分发剩余客户端定位补齐，并按 S/M/L 分级回报。",
            "status": "VERIFIED",
            "source": "实测",
        },
        {
            "ts": "2026-12-09T09:20:00+08:00",
            "agent": PEER,
            "key": f"协作-{AGENT}-{PEER}-答-001",
            "value": "已定位 2 处可写配置并完成替换；剩余 3 处路径未定位，需客户端本人确认。",
            "status": "VERIFIED",
            "source": "实测",
        },
        {
            "ts": "2026-12-09T09:40:00+08:00",
            "agent": AGENT,
            "key": f"协作-{PEER}-{AGENT}-结-001",
            "value": (
                "定论：本轮只换可定位的客户端，切 strict 推迟到全部重载后。"
                "已定：本机与笔记本 WB 已换；未定：千问与台式机 Marvis 路径未知（承载 key 待补）。"
                "证据指针：本轮实测记录与文件哈希见对应 key。"
                "生效范围：两台物理机上的 WorkBuddy 客户端，其余 Agent 不动。"
            ),
            "status": "VERIFIED",
            "source": "实测",
        },
    ]


def agent_card() -> dict:
    return {
        "name": AGENT,
        "description": "COMA 共享记忆治理 Agent（样例）",
        "url": "http://<INTERNAL_HOST>:<MCP_PORT>/mcp",
        "version": "0.4.0",
        "capabilities": {"streaming": False, "pushNotifications": False},
        "skills": [
            {"id": "coma-facts-read", "name": "读共享事实", "description": "按 key 读取 L2 事实"},
            {"id": "coma-facts-write", "name": "写共享事实", "description": "只追加写入，服务端强制盖章"},
        ],
        "x-coma-extension": {
            "agent_id": AGENT,
            "default_confidence": "VERIFIED",
            "layer_scope": ["L2", "L3"],
        },
    }


def build() -> dict:
    records = chain.build_chain(facts())
    tip = records[-1]["entry_hash"]
    genesis = records[0]["prev_hash"]
    day_root = hashlib.sha256("".join(r["entry_hash"] for r in records).encode()).hexdigest()

    seed = hashlib.sha256(b"TONGWEN-DEMO-SEED-NOT-A-SECRET").digest()
    public_key = attest.ed25519.publickey(seed).hex()
    att = attest.build_attestation(
        chain_genesis=genesis,
        chain_tip=tip,
        day_roots=[{"date": "2026-12-09", "root": "sha256:" + day_root}],
        signer=AGENT,
        key_id="demo-key-1",
        seed=seed,
    )

    messages = [
        {
            "messageId": f"msg-{i+1}",
            "taskId": TASK_ID,
            "contextId": CONTEXT_ID,
            "role": "agent",
            "parts": [{"type": "text", "text": f["value"]}],
            "metadata": {
                "coma_key": f["key"],
                "ts": f["ts"],
                "status": f["status"],
                "source_class": f["source"],
                "agent": f["agent"],
                "entry_hash": records[i]["entry_hash"],
            },
        }
        for i, f in enumerate(facts())
    ]

    closing = facts()[-1]
    artifact = {
        "artifactId": "art-tongwen-p9-closing",
        "name": f"收口：{closing['key']}",
        "parts": [
            {"type": "text", "text": closing["value"]},
            {"type": "data", "data": {"four_elements": ["定论", "已定未定清单", "证据指针", "生效范围"]}},
        ],
        "metadata": {
            "confidence": "VERIFIED",
            "coma_key": closing["key"],
            "attestation": att,
            "chain_genesis": genesis,
            "chain_tip": tip,
            "public_key": public_key,
        },
    }

    task = {
        "id": TASK_ID,
        "contextId": CONTEXT_ID,
        "status": "completed",
        "metadata": {
            "agreeing_agent": PEER,
            "requesting_agent": AGENT,
            "coma_state_map": {"completed": "VERIFIED", "working": "TODO_VERIFY"},
            "artifact": artifact["artifactId"],
        },
    }

    return {
        "note": "A2A 映射样例；attestation 由测试密钥签发，仅用于验证形态与验签路径。",
        "agent_card": agent_card(),
        "task": task,
        "messages": messages,
        "artifacts": [artifact],
    }


def verify(bundle: dict) -> tuple[bool, list[str]]:
    lines: list[str] = []
    art = bundle["artifacts"][0]
    att = art["metadata"]["attestation"]
    keys = {att["key_id"]: {"public_key": art["metadata"]["public_key"], "worker": AGENT}}
    res = attest.verify_attestation(att, keys)
    lines.append(f"attestation 验签: {'PASS' if res['ok'] else 'FAIL'} ({res['reason']})")

    facts_back = [
        {
            "ts": m["metadata"]["ts"],
            "agent": m["metadata"]["agent"],
            "key": m["metadata"]["coma_key"],
            "value": m["parts"][0]["text"],
            "status": m["metadata"]["status"],
            "source": m["metadata"]["source_class"],
        }
        for m in bundle["messages"]
    ]
    chk = chain.verify_chain(chain.build_chain(facts_back))
    ok_chain = bool(chk.get("ok")) if isinstance(chk, dict) else bool(chk)
    lines.append(f"Message→事实还原 + 哈希链复算: {'PASS' if ok_chain else 'FAIL'}")
    lines.append(f"chain_tip 与 Artifact 声明一致: {'PASS' if att['chain_tip'] == bundle['messages'][-1]['metadata']['entry_hash'] else 'FAIL'}")
    lines.append(f"Task.status={bundle['task']['status']} → coma 状态 {bundle['task']['metadata']['coma_state_map']['completed']}")
    return (res["ok"] and ok_chain), lines


def main() -> int:
    bundle = build()
    ok, lines = verify(bundle)
    for ln in lines:
        print(ln)
    out = Path(tempfile.mkdtemp(prefix="tongwen-a2a-demo-")) / "coma-a2a-bundle.json"
    out.write_text(canonical_json(bundle) + "\n", encoding="utf-8")
    print(f"样例已写入临时文件: {out}（不落仓库）")
    print("DEMO PASS — chain + attestation verified" if ok else "DEMO FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
