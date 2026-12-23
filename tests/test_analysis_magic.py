"""Tests for stats, auto-detection, and Magic cracking."""

import base64

import pytest

from cipherscope.analysis.detector import detect_input
from cipherscope.analysis.magic import run_magic
from cipherscope.analysis.stats import analyze_text
from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload


@pytest.fixture(scope="module")
def reg():
    return initialize_registry()


def test_stats_and_kasiski(reg):
    pt = (
        "THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG AND THEN THE QUICK BROWN FOX "
        "RETURNS TO THE SECRET GARDEN WHERE WISDOM AND TRUTH ARE ALWAYS FOUND BY "
        "EVERY PILGRIM WHO SEEKS THE HIDDEN PATH THROUGH THE LIBER PRIMUS BOOK"
    )
    spec = reg.get("vigenere")
    ct = spec.fn(DataPayload.from_text(pt), spec.resolve_params({"mode": "encrypt", "key": "KEY", "alphabet": "EN"})).payload
    stats = analyze_text(ct, language="EN")
    assert stats["ic_en"] < 0.055
    candidates = [c["length"] for c in stats["kasiski"]["key_length_candidates"][:3]]
    assert 3 in candidates


def test_auto_detector():
    assert any(d["kind"] == "liber_primus" for d in detect_input(DataPayload.from_text("ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ")))
    assert any(d["kind"] == "hex" for d in detect_input(DataPayload.from_text("48 65 6c 6c 6f 20 57 6f 72 6c 64")))
    assert any(d["kind"] == "morse" for d in detect_input(DataPayload.from_text(".... . .-.. .-.. --- / .-- --- .-. .-.. -..")))
    assert any(d["kind"] == "binary_encoded" for d in detect_input(DataPayload.from_text("01001000 01101001")))
    b64 = base64.b64encode(b"Hello from CipherScope!").decode()
    assert any(d["kind"] == "base64" for d in detect_input(DataPayload.from_text(b64)))


def test_magic_cracks_caesar_and_layered_and_vigenere(reg):
    # Caesar
    res_c = run_magic(DataPayload.from_text("KHOOR ZRUOG"), timeout_ms=3000)
    assert any("HELLO WORLD" in r["output_preview"].upper() for r in res_c["results"])

    # Layered Base64 + XOR(0x42)
    pt = b"Welcome pilgrim to CipherScope"
    layered = base64.b64encode(bytes(b ^ 0x42 for b in pt)).decode()
    res_l = run_magic(DataPayload.from_text(layered), timeout_ms=3500, depth=2)
    assert any("WELCOME PILGRIM" in r["output_preview"].upper() for r in res_l["results"])

    # Vigenere
    vig_pt = (
        "WELCOME PILGRIM TO THE GREAT JOURNEY OF WISDOM AND TRUTH "
        "EVERY MESSAGE HIDES A KEY THAT MUST BE FOUND BY THE PATIENT SEEKER"
    )
    vig_spec = reg.get("vigenere")
    vig_ct = vig_spec.fn(DataPayload.from_text(vig_pt), vig_spec.resolve_params({"mode": "encrypt", "key": "SECRET", "alphabet": "EN"})).payload
    res_v = run_magic(vig_ct, timeout_ms=3500)
    assert any("WELCOME PILGRIM" in r["output_preview"].upper() for r in res_v["results"])
