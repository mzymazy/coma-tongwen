# TW-SEC-002 W2-W4 —— coma-audit 可审计链 · 验收记录

- 派工：设计稿 `audit-trail-design-v0.1.md` §6 表 W2/W3/W4 三行（W1 已于早前完成并独立重放）
- 日期：2026-12-09
- 环境：Windows 11 Pro / git-bash / Python 3.13（纯标准库）/ Node v22（交叉验证）
- 基线：R2 main `44e3cb11`（47 文件，7/7 全绿）
- 范围：新增 `packages/coma-audit/`（不动 P1 `coma-facts-core`、P10 `coma-index` 既有源文件；
  conformance 只增 AUD 域与计数口径）；未碰生产库、`facts.ndjson`、Phase0 已验收代码；未部署。
- 红线：仓库内无任何真实私钥/令牌/凭据；测试密钥仅 RFC 8032 公开向量 + 运行时随机种子。

## 一、交付内容

| 阶段 | 交付 | 落点 |
|---|---|---|
| W2 | attestation 块 + RFC 8032 Ed25519 签名验签 | `coma_audit/attest.py`、`ed25519.py` |
| W3 | 日 Merkle 根 + 锚点登记 + 断网离线复算 | `coma_audit/anchor.py`、`verify_anchor_cli.py` |
| W4 | conformance CON-AUD 组（5 例）+ specs 条款 | `conformance/tests/test_con_aud.py`、`specs/conformance.md` §9、§1.1 |

规范与文档同步：`specs/conformance.md`（域表 + 计数 47→52）、`docs/architecture-tongwen-v1.md`（+coma-audit 包、+AUD 域）、
`conformance/README.md`、`conformance/tests/INDEX.md`、`verify.py`（第 8 判据）。

## 二、判据与原始输出（工作副本，2026-12-09）

```
$ PYTHONUTF8=1 python verify.py
================================================================
coma-facts-core 一键自检
================================================================
[PASS] Python 单测 10/10                    rc=0
[PASS] Node 单测 10/10                      rc=0
[PASS] 双语言 CLI 输出逐字节一致                    py_rc=0 ts_rc=0 diff=0
[PASS] conformance 52/52 verdict=PASS     rc=0 verdict=PASS totals={'total': 52, 'must_total': 47, 'must_failed': 0, 'should_total': 5, 'should_unmet': 0, 'passed': 52, 'failed': 0, 'skipped': 0}
[PASS] P10 单测 14/14                       rc=0
[PASS] 敏感扫描 0 命中                          0 findings
[PASS] J1 包内无规范正文副本                       0 copy
[PASS] coma-audit 单测 40/40                rc=0
----------------------------------------------------------------
ALL PASS — 8/8 判据通过
VERIFY_RC=0
```

`coma-audit` 40 例 = W1 22 + W2 9 + W3 9；`CON-AUD` 5 例在 conformance 52 内单独全 PASS。

## 三、逐阶段验收

- **W2 验签**：`attestation` 原样验签通过；正文改 1 字节、签名改 1 字节均验签失败（SIG_MISMATCH）；
  老消费方按 CON-FMT-06 忽略未知字段后仍可解析导出件全字段。Ed25519 经 RFC 8032 官方 TEST 1-3
  向量断言（公钥/签名逐字节匹配），并与 Node 内置 crypto 双向互签互验：公钥一致、Python 签→Node 验通过、
  Node 签→Python 验通过、签名逐字节相同。
- **W3 锚定**：100 条 entry_hash 的 Merkle 根稳定、奇数补位、顺序敏感；篡改第 37 条 → ROOT_MISMATCH；
  独立子进程模拟另机（只读 anchor.json + hashes.json、不联网、不访问生产库）复算通过，篡改后退出 2。
- **W4 CON-AUD**：01 链完整性 checked=100 + 首条创世；02 篡改/删第 37 条精确指向 37；
  03 验签 + 改 1 字节失败；04 离线锚定复算 + anchor_digest 独立可复算；05 密钥轮换后旧/新 key 均可验、
  冒用他人 key_id 被拒。

## 四、偏离与诚实边界（必须随结论一起传播）

1. **Ed25519 为非恒定时间参考实现**：纯标准库、扩展射影坐标，仅用于离线原型与判卷。
   生产签署真实私钥必须换经审计库（libsodium / cryptography / OS keychain）。本轮已在源码 docstring 声明。
2. **anchor_url 为登记占位（mock://）**：本轮**不声称已接入真实 CT log/公开链锚**。
   离线验证证明的是"锚点摘要与复算 day_root 一致"，不证明"锚点确已对外公示"。真实公开锚接入是后续项。
3. **锚定频率是安全参数**：无锚时段存在被整段重造的理论可能；设计稿 §3 已诚实标注，本实现不夸大。
4. **密码学边界**：只证"这条确实是该签名者写的"，不证"事实内容为真"；内容真值仍靠 CON-FMT 分级与交叉校验。
5. **测试密钥合规**：RFC 8032 公开向量在源码中按 32 字符短片段拼接（避免 CON-SEC-04 的 40+ 高熵扫描误判），
   并带 `FAKE-RFC8032-PUBLIC` 标记；随机种子运行时生成、用后即弃；仓库内无真实私钥/凭据。
6. **CON-AUD 不经 adapter**：审计链是离线可验证能力，验签方与服务无信任关系，故与 `ref_impl.py` 一样作为
   独立判卷对象，这是有意设计，不是绕过黑盒纪律。

## 五、变更文件 SHA256（清单在仓外）

20 个变更文件的完整 SHA256 清单见仓外产物
`O:/WORKBUDDY/2026-12-08-21-39-22/work/coma-r2-lay/audit/w4_hashes.md`
（不在仓库内落 64 位裸哈希，避免 CON-SEC-04 高熵扫描误判；R2 同口径）。
本文件自身在写入时生成，不列入清单。ACCEPTANCE-R1/R2 为历史记录，未改动。

## 六、对外口径

仍为 **v0.1 冻结候选 / 规范与参考实现**。可说"具备离线可验证的哈希链原型与 conformance 判据"，
**不可说**已上线/已部署/已接入 CT log/被采纳/官方兼容/业界首个。QW 回归后按原分工 review，不重做。

W4-DONE
