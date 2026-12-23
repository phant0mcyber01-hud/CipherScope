"""Tests for advanced ciphers including Enigma historical vector and Hill matrix."""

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


def test_beaufort_and_autokey(reg):
    pt = "DEFENDTHEEASTWALLOFTHECASTLE"
    ct = _run(reg, "beaufort", pt, key="FORTIFICATION", alphabet="EN")
    assert _run(reg, "beaufort", ct.raw, key="FORTIFICATION", alphabet="EN").as_text() == pt

    ak_ct = _run(reg, "autokey", pt, mode="encrypt", key="QUEENLY", alphabet="EN")
    assert _run(reg, "autokey", ak_ct.raw, mode="decrypt", key="QUEENLY", alphabet="EN").as_text() == pt


def test_playfair_columnar_polybius_bifid(reg):
    pf_ct = _run(reg, "playfair", "INSTRUMENTS", mode="encrypt", key="MONARCHY", filler="X")
    assert pf_ct.as_text() == "GATLMZCLRQXA"
    assert _run(reg, "playfair", pf_ct.raw, mode="decrypt", key="MONARCHY", filler="X").as_text().startswith("INSTRUMENTS")

    col_pt = "WEAREDISCOVEREDFLEEATONCE"
    col_ct = _run(reg, "columnar_transposition", col_pt, mode="encrypt", key="ZEBRAS")
    assert _run(reg, "columnar_transposition", col_ct.raw, mode="decrypt", key="ZEBRAS").as_text() == col_pt

    pb_enc = _run(reg, "polybius", "HELLO WORLD", mode="encode", coords="15")
    assert _run(reg, "polybius", pb_enc.raw, mode="decode", coords="15").as_text() == "HELLO WORLD"

    bf_ct = _run(reg, "bifid", "FLEEATONCE", mode="encrypt", key="BGWKZQPNDSIOAXEFCLUMTHYVR", period=5)
    assert _run(reg, "bifid", bf_ct.raw, mode="decrypt", key="BGWKZQPNDSIOAXEFCLUMTHYVR", period=5).as_text() == "FLEEATONCE"


def test_hill_2x2_3x3_and_singular(reg):
    ct2 = _run(reg, "hill", "HELP", mode="encrypt", key="3,3,2,5")
    assert ct2.as_text() == "HIAT"
    assert _run(reg, "hill", ct2.raw, mode="decrypt", key="3,3,2,5").as_text() == "HELP"

    ct3 = _run(reg, "hill", "ACT", mode="encrypt", key="GYBNQKURP")
    assert ct3.as_text() == "POH"
    assert _run(reg, "hill", ct3.raw, mode="decrypt", key="GYBNQKURP").as_text() == "ACT"

    with pytest.raises(OperationError):
        _run(reg, "hill", "TEST", mode="encrypt", key="2,4,1,2")


def test_enigma_historical_vector_and_reciprocity(reg):
    # Classic Wehrmacht I vector: Rotors I-II-III, UKW-B, AAA, rings AAA -> AAAAA => BDZGO
    ct = _run(
        reg,
        "enigma",
        "AAAAA",
        rotor_left="I",
        rotor_middle="II",
        rotor_right="III",
        reflector="B",
        positions="AAA",
        rings="AAA",
        plugboard="",
    )
    assert ct.as_text() == "BDZGO"

    # Reciprocity with plugboard, custom rings, and double-stepping across middle notch E
    msg = "ENIGMAMACHINEDOUBLESTEPPINGVERIFICATION"
    params = dict(
        rotor_left="I",
        rotor_middle="II",
        rotor_right="III",
        reflector="B",
        positions="ADU",
        rings="FBR",
        plugboard="AB CD EF GH IJ",
    )
    enc = _run(reg, "enigma", msg, **params)
    dec = _run(reg, "enigma", enc.raw, **params)
    assert dec.as_text() == msg
