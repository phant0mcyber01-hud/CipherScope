"""Tests for encoders and utility operations."""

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


def test_base64_roundtrip_utf8_and_cyrillic(reg):
    for text in ["", "Hello, CipherScope!", "Привет, мир! ᚠᚢᚦ"]:
        enc = _run(reg, "base64_encode", text)
        dec = _run(reg, "base64_decode", enc.raw)
        assert dec.as_text() == text

    enc_url = _run(reg, "base64_encode", b"\xfb\xff\xfe", url_safe=True, strip_padding=True)
    assert "+" not in enc_url.as_text() and "=" not in enc_url.as_text()
    dec_url = _run(reg, "base64_decode", enc_url.raw, url_safe=True, lenient=True)
    assert dec_url.raw == b"\xfb\xff\xfe"


def test_base32_hex_binary_ascii_roundtrip(reg):
    sample = "Cicada 3301 — тест!"
    assert _run(reg, "base32_decode", _run(reg, "base32_encode", sample).raw).as_text() == sample
    assert _run(reg, "hex_decode", _run(reg, "hex_encode", sample, delimiter="0x").raw).as_text() == sample
    assert _run(reg, "hex_decode", _run(reg, "hex_encode", sample, delimiter="bsx").raw).as_text() == sample
    assert _run(reg, "binary_decode", _run(reg, "binary_encode", sample).raw).as_text() == sample
    assert _run(reg, "ascii_codes_decode", _run(reg, "ascii_codes_encode", sample).raw).as_text() == sample


def test_unicode_url_html_morse(reg):
    text = "Привет <b>&</b> ᚠ"
    assert _run(reg, "unicode_escape_decode", _run(reg, "unicode_escape_encode", text).raw).as_text() == text
    assert _run(reg, "unicode_escape_decode", _run(reg, "unicode_escape_encode", text, format="uplus").raw).as_text() == text
    assert _run(reg, "url_decode", _run(reg, "url_encode", "a=1&b=привет мир", encode_all=True).raw).as_text() == "a=1&b=привет мир"
    assert _run(reg, "html_entities_decode", _run(reg, "html_entities_encode", "<script>\"x\"</script>").raw).as_text() == '<script>"x"</script>'

    morse_en = _run(reg, "morse_encode", "HELLO WORLD", language="EN")
    assert _run(reg, "morse_decode", morse_en.raw, language="EN").as_text() == "HELLO WORLD"

    morse_ru = _run(reg, "morse_encode", "ПРИВЕТ МИР", language="RU")
    assert _run(reg, "morse_decode", morse_ru.raw, language="RU").as_text() == "ПРИВЕТ МИР"


def test_malformed_inputs_raise_operation_error(reg):
    with pytest.raises(OperationError):
        _run(reg, "hex_decode", "abc")
    with pytest.raises(OperationError):
        _run(reg, "binary_decode", "0101")
    with pytest.raises(OperationError):
        _run(reg, "base64_decode", "!!!invalid!!!", lenient=False)


def test_utilities(reg):
    assert _run(reg, "reverse_text", "abc def", mode="chars").as_text() == "fed cba"
    assert _run(reg, "reverse_text", "one two three", mode="words").as_text() == "three two one"
    assert _run(reg, "case_transform", "Hello", mode="upper").as_text() == "HELLO"
    assert _run(reg, "strip_filter", "A 1 B 2!", mode="keep_alphabet", alphabet="EN").as_text() == "AB"
