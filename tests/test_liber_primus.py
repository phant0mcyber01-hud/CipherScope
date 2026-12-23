"""Tests for the decoupled Liber Primus / Gematria Primus module."""

import pytest

from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload
from cipherscope.modules.liber_primus.gematria import CANONICAL_TABLE, GEMATRIA_PRIMUS, is_prime


@pytest.fixture(scope="module")
def reg():
    return initialize_registry()


def _run(reg, op_id: str, data: str, **params) -> tuple[DataPayload, dict]:
    spec = reg.get(op_id)
    out = spec.fn(DataPayload.from_text(data), spec.resolve_params(params))
    return out.payload, out.meta


def test_canonical_table_integrity():
    assert len(GEMATRIA_PRIMUS) == 29
    assert all(is_prime(e.prime) for e in GEMATRIA_PRIMUS)
    assert GEMATRIA_PRIMUS[0].rune == "ᚠ" and GEMATRIA_PRIMUS[0].prime == 2
    assert GEMATRIA_PRIMUS[-1].rune == "ᛠ" and GEMATRIA_PRIMUS[-1].prime == 109
    assert CANONICAL_TABLE.runes_to_latin("ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ") == "WELCOME PILGRIM"


def test_gematria_values_and_rune_ciphers(reg):
    runes, _ = _run(reg, "lp_latin_to_runes", "WELCOME PILGRIM")
    assert runes.as_text() == "ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ"

    _, meta = _run(reg, "lp_gematria_values", "ᚠᚢᚦ")
    assert meta["total_sum"] == 2 + 3 + 5

    # Atbash is reciprocal
    at1, _ = _run(reg, "lp_rune_atbash", runes.as_text())
    at2, _ = _run(reg, "lp_rune_atbash", at1.as_text())
    assert at2.as_text() == runes.as_text()

    # Shift round-trip
    sh_enc, _ = _run(reg, "lp_rune_shift", runes.as_text(), mode="encrypt", shift=7)
    sh_dec, _ = _run(reg, "lp_rune_shift", sh_enc.as_text(), mode="decrypt", shift=7)
    assert sh_dec.as_text() == runes.as_text()

    # Vigenere with skip-rune ᚠ round-trip
    msg = "ᚠᛁᚾᛞ•ᚦᛖ•ᛈᚪᚦ"
    v_enc, _ = _run(reg, "lp_rune_vigenere", msg, mode="encrypt", key="DIVINITY", skip_runes="ᚠ")
    assert v_enc.as_text().startswith("ᚠ")
    v_dec, _ = _run(reg, "lp_rune_vigenere", v_enc.as_text(), mode="decrypt", key="DIVINITY", skip_runes="ᚠ")
    assert v_dec.as_text() == msg

    # Totient shift round-trip
    t_enc, _ = _run(reg, "lp_prime_totient_shift", msg, mode="encrypt", formula="totient", prime_offset=0, skip_runes="ᚠ")
    t_dec, _ = _run(reg, "lp_prime_totient_shift", t_enc.as_text(), mode="decrypt", formula="totient", prime_offset=0, skip_runes="ᚠ")
    assert t_dec.as_text() == msg
