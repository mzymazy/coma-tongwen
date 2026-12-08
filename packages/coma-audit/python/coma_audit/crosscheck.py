# -*- coding: utf-8 -*-
"""W2 Ed25519 双实现互签互验交叉检查（Python 纯标准库 <-> Node 内置 crypto）。

流程：
  1. Python 用 secrets 生成随机 seed（不落盘到仓库，只写系统临时目录）
  2. Python 签名消息 -> Node 用同一 seed 派生公钥验签
  3. Node 签名同一消息 -> Python 验签
  4. 双方公钥逐字节比对

本脚本不依赖 cryptography；node 为已装运行时。密钥材料用后即删。
"""
import json
import os
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ed25519  # noqa: E402

NODE_SCRIPT = r"""
const crypto = require('node:crypto');
const fs = require('node:fs');
const [payloadPath, outPath] = process.argv.slice(2);
const p = JSON.parse(fs.readFileSync(payloadPath, 'utf8'));
const seed = Buffer.from(p.seed_hex, 'hex');
const pkcs8 = Buffer.concat([Buffer.from('302e020100300506032b657004220420', 'hex'), seed]);
const key = crypto.createPrivateKey({ key: pkcs8, format: 'der', type: 'pkcs8' });
const pk = crypto.createPublicKey(key).export({ format: 'der', type: 'spki' }).subarray(-32);
const msg = Buffer.from(p.msg_hex, 'hex');
const pySig = Buffer.from(p.py_sig_hex, 'hex');
const pyVerify = crypto.verify(null, msg, key, pySig);
const nodeSig = crypto.sign(null, msg, key);
fs.writeFileSync(outPath, JSON.stringify({
  pk_hex: pk.toString('hex'),
  node_sig_hex: nodeSig.toString('hex'),
  py_sig_verified_by_node: pyVerify
}));
"""


def main() -> dict:
    seed = secrets.token_bytes(32)
    msg = ("W2 交叉验证-中文-%d" % secrets.randbelow(10 ** 9)).encode("utf-8")
    pk = ed25519.publickey(seed)
    py_sig = ed25519.sign(msg, seed, pk)

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        payload = td / "payload.json"
        out = td / "out.json"
        nodejs = td / "cross.cjs"
        payload.write_text(json.dumps({
            "seed_hex": seed.hex(),
            "msg_hex": msg.hex(),
            "py_sig_hex": py_sig.hex(),
        }), encoding="utf-8")
        nodejs.write_text(NODE_SCRIPT, encoding="utf-8")
        proc = subprocess.run(["node", str(nodejs), str(payload), str(out)],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError("node crosscheck failed: " + proc.stderr)
        result = json.loads(out.read_text(encoding="utf-8"))

    node_pk = bytes.fromhex(result["pk_hex"])
    node_sig = bytes.fromhex(result["node_sig_hex"])
    checks = {
        "pk_python_equals_node": pk == node_pk,
        "py_sig_verified_by_node": result["py_sig_verified_by_node"] is True,
        "node_sig_verified_by_python": ed25519.verify(node_sig, msg, pk) is True,
        "node_sig_equals_py_sig": node_sig == py_sig,
    }
    assert all(checks.values()), checks
    return {"checks": checks, "result": "OK"}


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False))
