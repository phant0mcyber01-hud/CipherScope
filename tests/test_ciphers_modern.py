"""Tests for modern cryptography and hash/HMAC operations."""

import pytest

from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload


@pytest.fixture(scope="module")
def reg():
    return initialize_registry()


def _run(reg, op_id: str, data: str | bytes, **params) -> DataPayload:
    spec = reg.get(op_id)
    payload = DataPayload.from_bytes(data) if isinstance(data, bytes) else DataPayload.from_text(data)
    return spec.fn(payload, spec.resolve_params(params)).payload


@pytest.mark.parametrize("cipher_mode,iv", [
    ("ECB", ""),
    ("CBC", "0102030405060708090a0b0c0d0e0f10"),
    ("CTR", "0102030405060708090a0b0c0d0e0f10"),
    ("GCM", "0102030405060708090a0b0c"),
])
def test_aes_modes_roundtrip(reg, cipher_mode, iv):
    key = "00112233445566778899aabbccddeeff"
    pt = "CipherScope AES test payload — проверка!"
    ct = _run(
        reg,
        "aes_cipher",
        pt,
        mode="encrypt",
        cipher_mode=cipher_mode,
        key=key,
        key_format="hex",
        iv=iv,
        iv_format="hex",
        aad="hdr" if cipher_mode == "GCM" else "",
        input_format="utf8",
        output_format="base64",
    )
    dec = _run(
        reg,
        "aes_cipher",
        ct.raw,
        mode="decrypt",
        cipher_mode=cipher_mode,
        key=key,
        key_format="hex",
        iv=iv,
        iv_format="hex",
        aad="hdr" if cipher_mode == "GCM" else "",
        input_format="base64",
        output_format="utf8",
    )
    assert dec.as_text() == pt


def test_chacha20_and_rc4_roundtrip(reg):
    key32 = "aa" * 32
    nonce16 = "bb" * 16
    pt = "Fast stream cipher test"
    ct = _run(reg, "chacha20_cipher", pt, key=key32, key_format="hex", nonce=nonce16, nonce_format="hex", input_format="utf8", output_format="hex")
    dec = _run(reg, "chacha20_cipher", ct.raw, key=key32, key_format="hex", nonce=nonce16, nonce_format="hex", input_format="hex", output_format="utf8")
    assert dec.as_text() == pt

    rc4_ct = _run(reg, "rc4_cipher", "Attack at dawn", key="Secret", key_format="utf8", drop=0, input_format="utf8", output_format="hex")
    assert rc4_ct.as_text().upper() == "45A01F645FC35B383552544B9BF5"
    rc4_dec = _run(reg, "rc4_cipher", rc4_ct.raw, key="Secret", key_format="utf8", drop=0, input_format="hex", output_format="utf8")
    assert rc4_dec.as_text() == "Attack at dawn"


def test_hashes_and_hmac(reg):
    assert _run(reg, "hash_digest", "abc", algorithm="sha256").as_text() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert _run(reg, "hash_digest", "abc", algorithm="md5").as_text() == "900150983cd24fb0d6963f7d28e17f72"
    mac = _run(reg, "hmac_digest", "message", algorithm="sha256", key="key", key_format="utf8")
    assert mac.as_text() == "6e9ef29b75fffc5b7abae527d58fdadb2fe42e7219011976917343065f58ed4a"
