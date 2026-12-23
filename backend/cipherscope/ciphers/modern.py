"""Modern cryptography (AES, ChaCha20, RC4) and cryptographic hashes/HMAC."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
from typing import Any

from cryptography.hazmat.primitives import padding as sym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from cipherscope.core.types import (
    DataPayload,
    OperationCategory,
    OperationError,
    OperationOutput,
    OperationSpec,
    ParamSpec,
)


def _decode_field(value: str, fmt: str, label: str) -> bytes:
    if fmt == "hex":
        cleaned = re.sub(r"(?:0[xX]|\\x|[^0-9a-fA-F])+", "", value)
        if not cleaned:
            return b""
        if len(cleaned) % 2 != 0:
            raise OperationError(f"{label} hex string must have an even length.", code="invalid_hex")
        return bytes.fromhex(cleaned)
    if fmt == "base64":
        cleaned = re.sub(r"\s+", "", value)
        if not cleaned:
            return b""
        rem = len(cleaned) % 4
        if rem:
            cleaned += "=" * (4 - rem)
        try:
            return base64.b64decode(cleaned)
        except Exception as exc:
            raise OperationError(f"Invalid Base64 for {label}: {exc}", code="invalid_base64") from exc
    return value.encode("utf-8")


def _encode_output(raw: bytes, fmt: str) -> DataPayload:
    if fmt == "hex":
        return DataPayload.from_text(raw.hex())
    if fmt == "base64":
        return DataPayload.from_text(base64.b64encode(raw).decode("ascii"))
    return DataPayload.from_bytes(raw)


def _aes_cipher(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    op_mode = params["mode"]
    cipher_mode = params["cipher_mode"]
    key = _decode_field(params["key"], params["key_format"], "Key")
    if len(key) not in (16, 24, 32):
        raise OperationError(
            f"AES key must be 16, 24, or 32 bytes (got {len(key)} bytes).",
            code="invalid_key",
        )

    data = _decode_field(payload.as_text(), params["input_format"], "Input") if params["input_format"] != "utf8" else payload.raw
    iv = _decode_field(params["iv"], params["iv_format"], "IV/Nonce") if cipher_mode != "ECB" else b""
    aad = params["aad"].encode("utf-8") if params["aad"] else None

    try:
        if cipher_mode == "GCM":
            if len(iv) != 12:
                raise OperationError(f"AES-GCM nonce must be 12 bytes (got {len(iv)} bytes).", code="invalid_iv")
            aesgcm = AESGCM(key)
            result = aesgcm.encrypt(iv, data, aad) if op_mode == "encrypt" else aesgcm.decrypt(iv, data, aad)
        elif cipher_mode == "ECB":
            cipher = Cipher(algorithms.AES(key), modes.ECB())
            if op_mode == "encrypt":
                padder = sym_padding.PKCS7(128).padder()
                padded = padder.update(data) + padder.finalize()
                enc = cipher.encryptor()
                result = enc.update(padded) + enc.finalize()
            else:
                dec = cipher.decryptor()
                padded = dec.update(data) + dec.finalize()
                unpadder = sym_padding.PKCS7(128).unpadder()
                result = unpadder.update(padded) + unpadder.finalize()
        elif cipher_mode == "CBC":
            if len(iv) != 16:
                raise OperationError(f"AES-CBC IV must be 16 bytes (got {len(iv)} bytes).", code="invalid_iv")
            cipher = Cipher(algorithms.AES(key), modes.CBC(iv))
            if op_mode == "encrypt":
                padder = sym_padding.PKCS7(128).padder()
                padded = padder.update(data) + padder.finalize()
                enc = cipher.encryptor()
                result = enc.update(padded) + enc.finalize()
            else:
                dec = cipher.decryptor()
                padded = dec.update(data) + dec.finalize()
                unpadder = sym_padding.PKCS7(128).unpadder()
                result = unpadder.update(padded) + unpadder.finalize()
        else:  # CTR
            if len(iv) != 16:
                raise OperationError(f"AES-CTR nonce must be 16 bytes (got {len(iv)} bytes).", code="invalid_iv")
            cipher = Cipher(algorithms.AES(key), modes.CTR(iv))
            proc = cipher.encryptor() if op_mode == "encrypt" else cipher.decryptor()
            result = proc.update(data) + proc.finalize()
    except OperationError:
        raise
    except Exception as exc:
        raise OperationError(f"AES {cipher_mode} {op_mode} failed: {exc}", code="crypto_error") from exc

    return OperationOutput(_encode_output(result, params["output_format"]))


def _chacha20_cipher(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    key = _decode_field(params["key"], params["key_format"], "Key")
    nonce = _decode_field(params["nonce"], params["nonce_format"], "Nonce")
    if len(key) != 32:
        raise OperationError(f"ChaCha20 key must be 32 bytes (got {len(key)} bytes).", code="invalid_key")
    if len(nonce) != 16:
        raise OperationError(
            f"ChaCha20 nonce must be 16 bytes for cryptography's raw ChaCha20 (got {len(nonce)} bytes).",
            code="invalid_iv",
        )
    data = _decode_field(payload.as_text(), params["input_format"], "Input") if params["input_format"] != "utf8" else payload.raw
    cipher = Cipher(algorithms.ChaCha20(key, nonce), mode=None)
    proc = cipher.encryptor()
    result = proc.update(data) + proc.finalize()
    return OperationOutput(_encode_output(result, params["output_format"]))


def _rc4_bytes(data: bytes, key: bytes, drop: int = 0) -> bytes:
    if not key:
        raise OperationError("RC4 key cannot be empty.", code="invalid_key")
    s = list(range(256))
    j = 0
    klen = len(key)
    for i in range(256):
        j = (j + s[i] + key[i % klen]) & 0xFF
        s[i], s[j] = s[j], s[i]

    i = 0
    j = 0
    for _ in range(drop):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]

    out = bytearray(len(data))
    for idx, b in enumerate(data):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        out[idx] = b ^ s[(s[i] + s[j]) & 0xFF]
    return bytes(out)


def _rc4_cipher(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    key = _decode_field(params["key"], params["key_format"], "Key")
    data = _decode_field(payload.as_text(), params["input_format"], "Input") if params["input_format"] != "utf8" else payload.raw
    drop = max(0, int(params["drop"]))
    result = _rc4_bytes(data, key, drop=drop)
    return OperationOutput(_encode_output(result, params["output_format"]))


def _hash_digest(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    algo = params["algorithm"].lower()
    if algo == "sha256":
        h = hashlib.sha256(payload.raw)
    elif algo == "sha512":
        h = hashlib.sha512(payload.raw)
    elif algo == "sha1":
        h = hashlib.sha1(payload.raw)
    elif algo == "md5":
        h = hashlib.md5(payload.raw)
    elif algo == "blake2b":
        h = hashlib.blake2b(payload.raw)
    else:
        raise OperationError(f"Unsupported hash algorithm: {algo}", code="invalid_param")
    digest = h.hexdigest()
    if params["uppercase"]:
        digest = digest.upper()
    return OperationOutput(DataPayload.from_text(digest))


def _hmac_digest(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    key = _decode_field(params["key"], params["key_format"], "Key")
    algo = params["algorithm"].lower()
    if algo not in ("sha256", "sha512", "sha1", "md5"):
        raise OperationError(f"Unsupported HMAC algorithm: {algo}", code="invalid_param")
    mac = hmac.new(key, payload.raw, getattr(hashlib, algo)).hexdigest()
    if params["uppercase"]:
        mac = mac.upper()
    return OperationOutput(DataPayload.from_text(mac))


def get_modern_crypto_operations() -> list[OperationSpec]:
    fmt_opts = [
        {"value": "utf8", "label": "UTF-8"},
        {"value": "hex", "label": "Hex"},
        {"value": "base64", "label": "Base64"},
    ]
    key_opts = [
        {"value": "utf8", "label": "UTF-8"},
        {"value": "hex", "label": "Hex"},
    ]
    return [
        OperationSpec(
            id="aes_cipher",
            name="AES",
            name_ru="AES",
            category=OperationCategory.CIPHER_MODERN,
            description="AES-128/192/256 encryption & decryption (ECB, CBC, CTR, GCM) backed by OpenSSL.",
            description_ru="Шифрование и расшифровка AES-128/192/256 (ECB, CBC, CTR, GCM) на базе OpenSSL.",
            params=[
                ParamSpec(
                    "mode",
                    "Operation",
                    "Операция",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec(
                    "cipher_mode",
                    "Mode",
                    "Режим",
                    "select",
                    "CBC",
                    options=[
                        {"value": "CBC", "label": "CBC (PKCS7)"},
                        {"value": "ECB", "label": "ECB (PKCS7)"},
                        {"value": "CTR", "label": "CTR"},
                        {"value": "GCM", "label": "GCM (AEAD)"},
                    ],
                ),
                ParamSpec("key", "Key (16/24/32 B)", "Ключ (16/24/32 Б)", "text", "00112233445566778899aabbccddeeff"),
                ParamSpec("key_format", "Key format", "Формат ключа", "select", "hex", options=key_opts),
                ParamSpec("iv", "IV / Nonce", "IV / Nonce", "text", "0102030405060708090a0b0c0d0e0f10"),
                ParamSpec("iv_format", "IV format", "Формат IV", "select", "hex", options=key_opts),
                ParamSpec("aad", "AAD (GCM optional)", "AAD (для GCM)", "text", ""),
                ParamSpec("input_format", "Input format", "Формат входа", "select", "hex", options=fmt_opts),
                ParamSpec("output_format", "Output format", "Формат выхода", "select", "utf8", options=fmt_opts),
            ],
            fn=_aes_cipher,
            tags=["aes", "modern", "block", "gcm", "cbc"],
        ),
        OperationSpec(
            id="chacha20_cipher",
            name="ChaCha20",
            name_ru="ChaCha20",
            category=OperationCategory.CIPHER_MODERN,
            description="High-speed ChaCha20 stream cipher (32-byte key, 16-byte nonce).",
            description_ru="Потоковый шифр ChaCha20 (ключ 32 байта, nonce 16 байт).",
            params=[
                ParamSpec("key", "Key (32 B)", "Ключ (32 Б)", "text", "00" * 32),
                ParamSpec("key_format", "Key format", "Формат ключа", "select", "hex", options=key_opts),
                ParamSpec("nonce", "Nonce (16 B)", "Nonce (16 Б)", "text", "00" * 16),
                ParamSpec("nonce_format", "Nonce format", "Формат Nonce", "select", "hex", options=key_opts),
                ParamSpec("input_format", "Input format", "Формат входа", "select", "hex", options=fmt_opts),
                ParamSpec("output_format", "Output format", "Формат выхода", "select", "utf8", options=fmt_opts),
            ],
            fn=_chacha20_cipher,
            tags=["chacha20", "stream", "modern"],
        ),
        OperationSpec(
            id="rc4_cipher",
            name="RC4",
            name_ru="RC4",
            category=OperationCategory.CIPHER_MODERN,
            description="Symmetric RC4 stream cipher with optional RC4-dropN keystream discard.",
            description_ru="Симметричный потоковый шифр RC4 с опцией drop-N.",
            params=[
                ParamSpec("key", "Key", "Ключ", "text", "Key"),
                ParamSpec("key_format", "Key format", "Формат ключа", "select", "utf8", options=key_opts),
                ParamSpec("drop", "Drop bytes (RC4-dropN)", "Пропустить байт (dropN)", "number", 0, min=0, max=65536),
                ParamSpec("input_format", "Input format", "Формат входа", "select", "utf8", options=fmt_opts),
                ParamSpec("output_format", "Output format", "Формат выхода", "select", "hex", options=fmt_opts),
            ],
            fn=_rc4_cipher,
            tags=["rc4", "arc4", "stream"],
        ),
        OperationSpec(
            id="hash_digest",
            name="Hash (MD5 / SHA / BLAKE2)",
            name_ru="Хеш (MD5 / SHA / BLAKE2)",
            category=OperationCategory.HASH,
            description="Compute cryptographic digests (MD5, SHA-1, SHA-256, SHA-512, BLAKE2b).",
            description_ru="Вычисление хеш-сумм (MD5, SHA-1, SHA-256, SHA-512, BLAKE2b).",
            params=[
                ParamSpec(
                    "algorithm",
                    "Algorithm",
                    "Алгоритм",
                    "select",
                    "sha256",
                    options=[
                        {"value": "md5", "label": "MD5"},
                        {"value": "sha1", "label": "SHA-1"},
                        {"value": "sha256", "label": "SHA-256"},
                        {"value": "sha512", "label": "SHA-512"},
                        {"value": "blake2b", "label": "BLAKE2b"},
                    ],
                ),
                ParamSpec("uppercase", "Uppercase hex", "Верхний регистр", "boolean", False),
            ],
            fn=_hash_digest,
            reversible=False,
            tags=["hash", "md5", "sha1", "sha256", "sha512", "blake2b"],
        ),
        OperationSpec(
            id="hmac_digest",
            name="HMAC",
            name_ru="HMAC",
            category=OperationCategory.HASH,
            description="Keyed-Hash Message Authentication Code.",
            description_ru="Код аутентификации сообщения (HMAC).",
            params=[
                ParamSpec(
                    "algorithm",
                    "Algorithm",
                    "Алгоритм",
                    "select",
                    "sha256",
                    options=[
                        {"value": "sha256", "label": "HMAC-SHA256"},
                        {"value": "sha512", "label": "HMAC-SHA512"},
                        {"value": "sha1", "label": "HMAC-SHA1"},
                        {"value": "md5", "label": "HMAC-MD5"},
                    ],
                ),
                ParamSpec("key", "Secret key", "Секретный ключ", "text", "secret"),
                ParamSpec("key_format", "Key format", "Формат ключа", "select", "utf8", options=key_opts),
                ParamSpec("uppercase", "Uppercase hex", "Верхний регистр", "boolean", False),
            ],
            fn=_hmac_digest,
            reversible=False,
            tags=["hmac", "mac", "auth"],
        ),
    ]
