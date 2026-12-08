# P10 `coma-index` — 只读派生索引

依据 `specs/coma-facts-v1.md` §10 与 `docs/architecture-tongwen-v1.md` P10。联邦制：各家库自治，本包只搬**可检索元数据与指针**，不搬正文、不开写入口、不做统一存储。

## 接口

```python
from coma_index import classify_layer, lint_layer, build_index, search, verify_pointer

lint_layer(fact, private_sources=None)   # §10.2/§10.3 服务端分层 lint（CON-LAY-01/02/03/07）
build_index(facts)                       # 只收 L2/L3，产出八字段条目（CON-LAY-04）
search(index, query, audience="internal")# external 只认 external-readonly（CON-LAY-05）
verify_pointer(entry, content)           # canonical JSON + SHA256 复算（CON-LAY-06）
```

CLI（只读自检）：`python packages/coma-index/python/cli.py`

## 硬边界

- `L0`/`L1`（含 `scope=personal`）MUST NOT 入索引；`summary` ≤ 200 码点且不得含凭据。
- 索引条目恰好八字段，不得出现 `value`/`body`/`text`/`content` 等正文字段。
- `content_hash` 按 R1 §2.1.3 canonical JSON + SHA256；取回正文前复算，不符即拒。
- 不做厂商私有库镜像/逆向适配器/跨库原子写。对外零写入口不变。

## 测试

`python -m unittest discover -s packages/coma-index/tests -v`（14 例）。
