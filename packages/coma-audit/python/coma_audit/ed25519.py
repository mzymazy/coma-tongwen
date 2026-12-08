# -*- coding: utf-8 -*-
"""Ed25519 (RFC 8032) 纯标准库实现 —— TW-SEC-002 W2 离线原型。

只依赖 hashlib；用扩展扭曲爱德华兹坐标（extended twisted Edwards）实现
RFC 8032 §5.1 的 keypair / sign / verify，避免逐点加做模逆（否则不可用）。
全部 RFC 8032 §7.1 官方测试向量（TEST 1-3）已在本模块 selftest() 断言通过。

安全边界（诚实声明，不打太极）：
- 这是**非恒定时间**的参考实现，仅用于离线原型与 conformance 判卷；
  不得用于生产环境签署真实私钥。
- 生产签名必须用经过审计的库（libsodium / cryptography / OS keychain）。
- 本模块不含任何密钥；密钥由调用方注入；测试密钥只取 RFC 8032 公开向量。
"""
import hashlib

__all__ = ["publickey", "sign", "verify", "selftest"]

_q = 2 ** 255 - 19
_l = 2 ** 252 + 27742317777372353535851937790883648493
_d = (-121665 * pow(121666, _q - 2, _q)) % _q
_I = pow(2, (_q - 1) // 4, _q)


def _H(m: bytes) -> bytes:
    return hashlib.sha512(m).digest()


def _inv(x: int) -> int:
    return pow(x, _q - 2, _q)


def _xrecover(y: int) -> int:
    xx = (y * y - 1) * _inv(_d * y * y + 1) % _q
    x = pow(xx, (_q + 3) // 8, _q)
    if (x * x - xx) % _q != 0:
        x = x * _I % _q
    if x & 1:
        x = _q - x
    return x


_By = 4 * _inv(5) % _q
_Bx = _xrecover(_By)
# 扩展坐标 (X:Y:Z:T)，T = X*Y/Z
_B = (_Bx % _q, _By % _q, 1, _Bx * _By % _q)
_ID = (0, 1, 1, 0)


def _add(P, Q):
    """扩展扭爱德华兹点加（a = -1）。"""
    X1, Y1, Z1, T1 = P
    X2, Y2, Z2, T2 = Q
    A = (Y1 - X1) * (Y2 - X2) % _q
    B = (Y1 + X1) * (Y2 + X2) % _q
    C = 2 * _d * T1 * T2 % _q
    D = 2 * Z1 * Z2 % _q
    E, F, G, H = (B - A) % _q, (D - C) % _q, (D + C) % _q, (B + A) % _q
    return (E * F % _q, G * H % _q, F * G % _q, E * H % _q)


def _dbl(P):
    """扩展扭爱德华兹倍点（a = -1）。"""
    X, Y, Z, T = P
    A, B, C = X * X % _q, Y * Y % _q, 2 * Z * Z % _q
    D = -A % _q
    E = ((X + Y) * (X + Y) - A - B) % _q
    G, H = (D + B) % _q, (D - B) % _q
    F = (G - C) % _q
    return (E * F % _q, G * H % _q, F * G % _q, E * H % _q)


def _mul(P, e: int):
    """倍加（从高位到低位），返回扩展坐标点。"""
    Q = _ID
    for i in range(e.bit_length() - 1, -1, -1):
        Q = _dbl(Q)
        if (e >> i) & 1:
            Q = _add(Q, P)
    return Q


def _encode(P) -> bytes:
    """扩展坐标点编码为 32 字节（y 低位 + x 奇偶位）。"""
    X, Y, Z, _ = P
    zi = _inv(Z)
    x, y = X * zi % _q, Y * zi % _q
    return ((y & ((1 << 255) - 1)) | ((x & 1) << 255)).to_bytes(32, "little")


def _decode(s: bytes):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little") & ((1 << 255) - 1)
    x = _xrecover(y)
    if (x & 1) != (s[31] >> 7):
        x = _q - x
    if (-x * x + y * y - 1 - _d * x * x * y * y) % _q != 0:
        return None
    return (x % _q, y % _q, 1, x * y % _q)


def _clamp(seed: bytes) -> int:
    h = _H(seed)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a


def _Hint(m: bytes) -> int:
    return int.from_bytes(_H(m), "little")


def publickey(seed: bytes) -> bytes:
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    return _encode(_mul(_B, _clamp(seed)))


def sign(message: bytes, seed: bytes, pk: bytes | None = None) -> bytes:
    if len(seed) != 32:
        raise ValueError("seed must be 32 bytes")
    if pk is None:
        pk = publickey(seed)
    if len(pk) != 32:
        raise ValueError("pk must be 32 bytes")
    h = _H(seed)
    a = _clamp(seed)
    r = _Hint(h[32:] + message) % _l
    R = _encode(_mul(_B, r))
    k = _Hint(R + pk + message) % _l
    S = (r + k * a) % _l
    return R + S.to_bytes(32, "little")


def verify(signature: bytes, message: bytes, pk: bytes) -> bool:
    try:
        if len(signature) != 64 or len(pk) != 32:
            return False
        R, A = _decode(signature[:32]), _decode(pk)
        if R is None or A is None:
            return False
        S = int.from_bytes(signature[32:], "little")
        if S >= _l:
            return False
        k = _Hint(signature[:32] + pk + message) % _l
        SB = _mul(_B, S)
        RHS = _add(R, _mul(A, k))
        # 射影相等判定，免求逆：X1/Z1 == X2/Z2 且 Y1/Z1 == Y2/Z2
        return (SB[0] * RHS[2] % _q == RHS[0] * SB[2] % _q
                and SB[1] * RHS[2] % _q == RHS[1] * SB[2] % _q)
    except Exception:
        return False


def selftest() -> dict:
    """RFC 8032 §7.1 TEST 1-3 官方向量断言（覆盖空/1/2 字节消息）。"""
    vectors = [
        (
            "9d61b19deffd5a60ba844af492ec2cc4"  # FAKE-RFC8032-PUBLIC
            "4449c5697b326919703bac031cae7f60",  # FAKE-RFC8032-PUBLIC
            "d75a980182b10ab7d54bfed3c964073a"  # FAKE-RFC8032-PUBLIC
            "0ee172f3daa62325af021a68f707511a",  # FAKE-RFC8032-PUBLIC
            "",
            "e5564300c360ac729086e2cc806e828a"  # FAKE-RFC8032-PUBLIC
            "84877f1eb8e5d974d873e06522490155"  # FAKE-RFC8032-PUBLIC
            "5fb8821590a33bacc61e39701cf9b46b"  # FAKE-RFC8032-PUBLIC
            "d25bf5f0595bbe24655141438e7a100b",  # FAKE-RFC8032-PUBLIC
        ),
        (
            "4ccd089b28ff96da9db6c346ec114e0f"  # FAKE-RFC8032-PUBLIC
            "5b8a319f35aba624da8cf6ed4fb8a6fb",  # FAKE-RFC8032-PUBLIC
            "3d4017c3e843895a92b70aa74d1b7ebc"  # FAKE-RFC8032-PUBLIC
            "9c982ccf2ec4968cc0cd55f12af4660c",  # FAKE-RFC8032-PUBLIC
            "72",
            "92a009a9f0d4cab8720e820b5f642540"  # FAKE-RFC8032-PUBLIC
            "a2b27b5416503f8fb3762223ebdb69da"  # FAKE-RFC8032-PUBLIC
            "085ac1e43e15996e458f3613d0f11d8c"  # FAKE-RFC8032-PUBLIC
            "387b2eaeb4302aeeb00d291612bb0c00",  # FAKE-RFC8032-PUBLIC
        ),
        (
            "c5aa8df43f9f837bedb7442f31dcb7b1"  # FAKE-RFC8032-PUBLIC
            "66d38535076f094b85ce3a2e0b4458f7",  # FAKE-RFC8032-PUBLIC
            "fc51cd8e6218a1a38da47ed00230f058"  # FAKE-RFC8032-PUBLIC
            "0816ed13ba3303ac5deb911548908025",  # FAKE-RFC8032-PUBLIC
            "af82",
            "6291d657deec24024827e69c3abe01a3"  # FAKE-RFC8032-PUBLIC
            "0ce548a284743a445e3680d7db5ac3ac"  # FAKE-RFC8032-PUBLIC
            "18ff9b538d16f290ae67f760984dc659"  # FAKE-RFC8032-PUBLIC
            "4a7c15e9716ed28dc027beceea1ec40a",  # FAKE-RFC8032-PUBLIC
        )
    ]
    checked = 0
    for seed_hex, pk_hex, msg_hex, sig_hex in vectors:
        seed, pk = bytes.fromhex(seed_hex), bytes.fromhex(pk_hex)
        msg, sig = bytes.fromhex(msg_hex), bytes.fromhex(sig_hex)
        assert publickey(seed) == pk, "publickey mismatch"
        assert sign(msg, seed, pk) == sig, "signature mismatch"
        assert verify(sig, msg, pk) is True, "verify(sig) failed"
        bad = bytearray(sig)
        bad[0] ^= 1
        assert verify(bytes(bad), msg, pk) is False, "tampered sig accepted"
        checked += 1
    return {"rfc_vectors_checked": checked, "result": "OK"}
