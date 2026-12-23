"""Tests for classical ciphers."""

import pytest

from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload, OperationError


@pytest.fixture(scope="module")
def reg():
    return initialize_registry()


def _run(reg, op_id: str, data: str | bytes, **params) -> DataPayload:
    spec = reg.get(op_id)
    payload = DataPayload.from_bytes(data) if isinstance(data, bytes) else DataPayload.from_text(data)
    return spec.fn(payload, spec.resolve_params(params)).payload


def test_caesar_en_ru_and_custom(reg):
    pt_en = "Hello, World! 123"
    ct_en = _run(reg, "caesar", pt_en, mode="encrypt", shift=3, alphabet="EN")
    assert ct_en.as_text() == "Khoor, Zruog! 123"
    assert _run(reg, "caesar", ct_en.raw, mode="decrypt", shift=3, alphabet="EN").as_text() == pt_en

    pt_ru = "Привет, Мир! Ёжик"
    ct_ru = _run(reg, "caesar", pt_ru, mode="encrypt", shift=5, alphabet="RU")
    assert _run(reg, "caesar", ct_ru.raw, mode="decrypt", shift=5, alphabet="RU").as_text() == pt_ru


def test_rot13_rot47_atbash(reg):
    assert _run(reg, "rot13", _run(reg, "rot13", "CipherScope").raw).as_text() == "CipherScope"
    assert _run(reg, "rot47", _run(reg, "rot47", "Hello! 123 ~").raw).as_text() == "Hello! 123 ~"
    assert _run(reg, "atbash", "ABCxyz", alphabet="EN").as_text() == "ZYXcba"
    assert _run(reg, "atbash", _run(reg, "atbash", "Привет", alphabet="RU").raw, alphabet="RU").as_text() == "Привет"


def test_affine_and_validation(reg):
    pt = "ATTACK AT DAWN"
    ct = _run(reg, "affine", pt, mode="encrypt", a=5, b=8, alphabet="EN")
    assert _run(reg, "affine", ct.raw, mode="decrypt", a=5, b=8, alphabet="EN").as_text() == pt
    with pytest.raises(OperationError):
        _run(reg, "affine", pt, mode="encrypt", a=13, b=5, alphabet="EN")


def test_vigenere_rail_fence_substitution_xor(reg):
    pt = "Welcome pilgrim to the great journey!"
    ct = _run(reg, "vigenere", pt, mode="encrypt", key="CICADA", alphabet="EN")
    assert _run(reg, "vigenere", ct.raw, mode="decrypt", key="CICADA", alphabet="EN").as_text() == pt

    rf_pt = "WEAREDISCOVEREDFLEEATONCE"
    rf_ct = _run(reg, "rail_fence", rf_pt, mode="encrypt", rails=3, offset=0)
    assert rf_ct.as_text() == "WECRLTEERDSOEEFEAOCAIVDEN"
    assert _run(reg, "rail_fence", rf_ct.raw, mode="decrypt", rails=3, offset=0).as_text() == rf_pt

    sub_ct = _run(reg, "substitution", "Cipher Scope!", mode="encrypt", key="ZEBRAS", alphabet="EN")
    assert _run(reg, "substitution", sub_ct.raw, mode="decrypt", key="ZEBRAS", alphabet="EN").as_text() == "Cipher Scope!"

    xor_hex = _run(reg, "xor", "secret message", key="42ab", key_format="hex", output_format="hex")
    xor_dec = _run(reg, "xor", xor_hex.raw, key="42ab", key_format="hex", input_format="hex", output_format="raw")
    assert xor_dec.as_text() == "secret message"
