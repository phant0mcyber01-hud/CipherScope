"""Classical ciphers optimized with C-backed str.translate and chunked int XOR."""

from __future__ import annotations

from functools import lru_cache
import re
from typing import Any

from cipherscope.core.alphabets import ALPHABET_OPTIONS, EN, mod_inv, resolve_alphabet
from cipherscope.core.types import (
    DataPayload,
    OperationCategory,
    OperationError,
    OperationOutput,
    OperationSpec,
    ParamSpec,
)

_HEX_CLEAN_RE = re.compile(r"(?:0[xX]|\\x|[^0-9a-fA-F])+")


@lru_cache(maxsize=512)
def _caesar_table(alpha: str, shift: int) -> dict[int, int]:
    upper = alpha.upper()
    lower = alpha.lower()
    m = len(upper)
    s = shift % m
    shifted_u = upper[s:] + upper[:s]
    shifted_l = lower[s:] + lower[:s]
    return str.maketrans(upper + lower, shifted_u + shifted_l)


@lru_cache(maxsize=64)
def _atbash_table(alpha: str) -> dict[int, int]:
    upper = alpha.upper()
    lower = alpha.lower()
    return str.maketrans(upper + lower, upper[::-1] + lower[::-1])


@lru_cache(maxsize=1)
def _rot47_table() -> dict[int, int]:
    src = "".join(chr(c) for c in range(33, 127))
    dst = "".join(chr(33 + ((c - 33 + 47) % 94)) for c in range(33, 127))
    return str.maketrans(src, dst)


@lru_cache(maxsize=512)
def _affine_table(alpha: str, a: int, b: int, decrypt: bool) -> dict[int, int]:
    upper = alpha.upper()
    lower = alpha.lower()
    m = len(upper)
    a_inv = mod_inv(a, m)
    if not decrypt:
        dst_u = "".join(upper[(a * i + b) % m] for i in range(m))
        dst_l = "".join(lower[(a * i + b) % m] for i in range(m))
    else:
        dst_u = "".join(upper[(a_inv * (i - b)) % m] for i in range(m))
        dst_l = "".join(lower[(a_inv * (i - b)) % m] for i in range(m))
    return str.maketrans(upper + lower, dst_u + dst_l)


@lru_cache(maxsize=256)
def _single_byte_xor_table(key_byte: int) -> bytes:
    return bytes(b ^ key_byte for b in range(256))


def fast_xor_bytes(data: bytes, key_bytes: bytes) -> bytes:
    """High-speed XOR using C bytes.translate for 1-byte keys and 16 KB C big-int chunks for multi-byte keys."""
    if not data:
        return b""
    klen = len(key_bytes)
    if klen == 1:
        kb = key_bytes[0]
        return data if kb == 0 else data.translate(_single_byte_xor_table(kb))

    n = len(data)
    chunk_size = 16384
    if n <= chunk_size:
        rep = (key_bytes * (n // klen + 1))[:n]
        return (int.from_bytes(data, "little") ^ int.from_bytes(rep, "little")).to_bytes(n, "little")

    # Align chunk size to a multiple of klen so the key stream stays phase-aligned across chunks
    aligned = max(klen, (chunk_size // klen) * klen)
    rep_full = key_bytes * (aligned // klen)
    rep_int = int.from_bytes(rep_full, "little")
    out = bytearray(n)
    mv = memoryview(data)
    pos = 0
    while pos + aligned <= n:
        chunk_int = int.from_bytes(mv[pos : pos + aligned], "little")
        out[pos : pos + aligned] = (chunk_int ^ rep_int).to_bytes(aligned, "little")
        pos += aligned
    if pos < n:
        rem = n - pos
        rep_tail = rep_full[:rem]
        tail_int = int.from_bytes(mv[pos:], "little") ^ int.from_bytes(rep_tail, "little")
        out[pos:] = tail_int.to_bytes(rem, "little")
    return bytes(out)


def _parse_key_bytes(key: str, fmt: str) -> bytes:
    if fmt == "hex":
        cleaned = _HEX_CLEAN_RE.sub("", key)
        if not cleaned:
            raise OperationError("Hex key cannot be empty.", code="invalid_key")
        if len(cleaned) % 2 != 0:
            raise OperationError("Hex key must have an even number of hex digits.", code="invalid_key")
        return bytes.fromhex(cleaned)
    raw = key.encode("utf-8")
    if not raw:
        raise OperationError("Key cannot be empty.", code="invalid_key")
    return raw


def _caesar(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    shift = int(params["shift"])
    if params["mode"] == "decrypt":
        shift = -shift
    return OperationOutput(DataPayload.from_text(payload.as_text().translate(_caesar_table(alpha, shift))))


def _rot13(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    return OperationOutput(DataPayload.from_text(payload.as_text().translate(_caesar_table(EN, 13))))


def _rot47(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    return OperationOutput(DataPayload.from_text(payload.as_text().translate(_rot47_table())))


def _atbash(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    return OperationOutput(DataPayload.from_text(payload.as_text().translate(_atbash_table(alpha))))


def _affine(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    a = int(params["a"])
    b = int(params["b"])
    tbl = _affine_table(alpha, a, b, params["mode"] == "decrypt")
    return OperationOutput(DataPayload.from_text(payload.as_text().translate(tbl)))


def _vigenere(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    upper = alpha.upper()
    lower = alpha.lower()
    m = len(upper)
    idx_u = {ch: i for i, ch in enumerate(upper)}
    idx_l = {ch: i for i, ch in enumerate(lower)}

    key_indices = [idx_u[ch] for ch in params["key"].upper() if ch in idx_u]
    if not key_indices:
        raise OperationError(
            "Vigenère key must contain at least one letter from the selected alphabet.",
            code="invalid_key",
        )
    if params["mode"] == "decrypt":
        key_indices = [(-k) % m for k in key_indices]

    klen = len(key_indices)
    out: list[str] = []
    append = out.append
    ki = 0
    for ch in payload.as_text():
        iu = idx_u.get(ch)
        if iu is not None:
            append(upper[(iu + key_indices[ki % klen]) % m])
            ki += 1
        else:
            il = idx_l.get(ch)
            if il is not None:
                append(lower[(il + key_indices[ki % klen]) % m])
                ki += 1
            else:
                append(ch)
    return OperationOutput(DataPayload.from_text("".join(out)))


def _rail_fence_indices(length: int, rails: int, offset: int) -> list[int]:
    cycle = 2 * (rails - 1)
    rows: list[list[int]] = [[] for _ in range(rails)]
    for i in range(length):
        pos = (i + offset) % cycle
        r = pos if pos < rails else cycle - pos
        rows[r].append(i)
    order: list[int] = []
    for row in rows:
        order.extend(row)
    return order


def _rail_fence(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text()
    rails = int(params["rails"])
    offset = int(params["offset"])
    if rails < 2:
        raise OperationError("Number of rails must be at least 2.", code="invalid_param")
    if offset < 0:
        raise OperationError("Offset cannot be negative.", code="invalid_param")
    if not text:
        return OperationOutput(DataPayload.from_text(""))

    order = _rail_fence_indices(len(text), rails, offset)
    if params["mode"] == "encrypt":
        out = "".join(text[idx] for idx in order)
    else:
        buf = [""] * len(text)
        for cipher_pos, plain_pos in enumerate(order):
            buf[plain_pos] = text[cipher_pos]
        out = "".join(buf)
    return OperationOutput(DataPayload.from_text(out))


def _build_substitution_alphabet(alpha: str, key: str) -> str:
    upper = alpha.upper()
    seen: set[str] = set()
    sub: list[str] = []
    for ch in key.upper():
        if ch in upper and ch not in seen:
            seen.add(ch)
            sub.append(ch)
    for ch in upper:
        if ch not in seen:
            seen.add(ch)
            sub.append(ch)
    return "".join(sub)


def _substitution(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    key = params["key"].strip()
    if not key:
        raise OperationError("Substitution key or keyword cannot be empty.", code="invalid_key")
    sub_upper = _build_substitution_alphabet(alpha, key)
    plain_upper = alpha.upper()
    plain_lower = alpha.lower()
    sub_lower = sub_upper.lower()

    if params["mode"] == "encrypt":
        tbl = str.maketrans(plain_upper + plain_lower, sub_upper + sub_lower)
    else:
        tbl = str.maketrans(sub_upper + sub_lower, plain_upper + plain_lower)

    return OperationOutput(
        DataPayload.from_text(payload.as_text().translate(tbl)),
        meta={"substitution_alphabet": sub_upper},
    )


def _xor(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    key_bytes = _parse_key_bytes(params["key"], params["key_format"])
    in_fmt = params["input_format"]
    out_fmt = params["output_format"]

    if in_fmt == "hex":
        cleaned = _HEX_CLEAN_RE.sub("", payload.as_text())
        if len(cleaned) % 2 != 0:
            raise OperationError("Hex input must have an even number of hex digits.", code="invalid_hex")
        data = bytes.fromhex(cleaned) if cleaned else b""
    else:
        data = payload.raw

    result = fast_xor_bytes(data, key_bytes)

    if out_fmt == "hex":
        return OperationOutput(DataPayload.from_text(result.hex(" ")))
    return OperationOutput(DataPayload.from_bytes(result))


def get_classic_cipher_operations() -> list[OperationSpec]:
    return [
        OperationSpec(
            id="caesar",
            name="Caesar Cipher",
            name_ru="Шифр Цезаря",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Shift letters by a fixed offset across English, Russian, or custom alphabets.",
            description_ru="Сдвиг букв на фиксированную величину для EN, RU или своего алфавита.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("shift", "Shift", "Сдвиг", "number", 3, min=-256, max=256),
                ParamSpec("alphabet", "Alphabet", "Алфавит", "select", "EN", options=ALPHABET_OPTIONS),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
            ],
            fn=_caesar,
            tags=["caesar", "shift", "classic"],
        ),
        OperationSpec(
            id="rot13",
            name="ROT13",
            name_ru="ROT13",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Reciprocal 13-letter shift on the English alphabet.",
            description_ru="Симметричный сдвиг на 13 позиций в английском алфавите.",
            params=[],
            fn=_rot13,
            tags=["rot13", "caesar", "classic"],
        ),
        OperationSpec(
            id="rot47",
            name="ROT47",
            name_ru="ROT47",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Reciprocal 47-character shift across printable ASCII (33–126).",
            description_ru="Симметричный сдвиг на 47 позиций по печатному ASCII (33–126).",
            params=[],
            fn=_rot47,
            tags=["rot47", "ascii", "classic"],
        ),
        OperationSpec(
            id="atbash",
            name="Atbash",
            name_ru="Атбаш",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Mirror alphabet cipher (A↔Z, А↔Я).",
            description_ru="Зеркальная подстановка алфавита (A↔Z, А↔Я).",
            params=[
                ParamSpec("alphabet", "Alphabet", "Алфавит", "select", "EN", options=ALPHABET_OPTIONS),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
            ],
            fn=_atbash,
            tags=["atbash", "mirror", "classic"],
        ),
        OperationSpec(
            id="affine",
            name="Affine Cipher",
            name_ru="Аффинный шифр",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Monoalphabetic substitution E(x) = (a·x + b) mod m.",
            description_ru="Моноалфавитная подстановка E(x) = (a·x + b) mod m.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("a", "Multiplier (a)", "Множитель (a)", "number", 5, min=1, max=255),
                ParamSpec("b", "Shift (b)", "Сдвиг (b)", "number", 8, min=0, max=255),
                ParamSpec("alphabet", "Alphabet", "Алфавит", "select", "EN", options=ALPHABET_OPTIONS),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
            ],
            fn=_affine,
            tags=["affine", "linear", "classic"],
        ),
        OperationSpec(
            id="vigenere",
            name="Vigenère Cipher",
            name_ru="Шифр Виженера",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Polyalphabetic keyword shift cipher supporting EN, RU, and custom alphabets.",
            description_ru="Полиалфавитный шифр с ключом для EN, RU и пользовательских алфавитов.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Key", "Ключ", "text", "KEY", placeholder="e.g. CICADA"),
                ParamSpec("alphabet", "Alphabet", "Алфавит", "select", "EN", options=ALPHABET_OPTIONS),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
            ],
            fn=_vigenere,
            tags=["vigenere", "polyalphabetic", "classic"],
        ),
        OperationSpec(
            id="rail_fence",
            name="Rail Fence Cipher",
            name_ru="Шифр «Железнодорожная изгородь»",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Zig-zag transposition across a chosen number of rails with optional offset.",
            description_ru="Зигзагообразная перестановка по заданному числу рельс и смещению.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("rails", "Rails", "Число рельс", "number", 3, min=2, max=50),
                ParamSpec("offset", "Offset", "Смещение", "number", 0, min=0, max=200),
            ],
            fn=_rail_fence,
            tags=["rail", "fence", "zigzag", "transposition"],
        ),
        OperationSpec(
            id="substitution",
            name="Simple Substitution",
            name_ru="Простая подстановка",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Substitute using either a full permutation or a keyword-derived alphabet.",
            description_ru="Подстановка по полной перестановке или алфавиту из ключевого слова.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Key / Alphabet", "Ключ / Алфавит", "text", "CIPHERSCOPE"),
                ParamSpec("alphabet", "Alphabet", "Алфавит", "select", "EN", options=ALPHABET_OPTIONS),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
            ],
            fn=_substitution,
            tags=["substitution", "monoalphabetic", "classic"],
        ),
        OperationSpec(
            id="xor",
            name="XOR",
            name_ru="XOR",
            category=OperationCategory.CIPHER_CLASSIC,
            description="Bitwise single-byte or repeating-key XOR cipher.",
            description_ru="Побитовый XOR с однобайтовым или повторяющимся ключом.",
            params=[
                ParamSpec("key", "Key", "Ключ", "text", "42", placeholder="text or hex"),
                ParamSpec(
                    "key_format",
                    "Key format",
                    "Формат ключа",
                    "select",
                    "hex",
                    options=[{"value": "utf8", "label": "UTF-8"}, {"value": "hex", "label": "Hex"}],
                ),
                ParamSpec(
                    "input_format",
                    "Input format",
                    "Формат входа",
                    "select",
                    "raw",
                    options=[{"value": "raw", "label": "Raw bytes / text"}, {"value": "hex", "label": "Hex"}],
                ),
                ParamSpec(
                    "output_format",
                    "Output format",
                    "Формат выхода",
                    "select",
                    "raw",
                    options=[{"value": "raw", "label": "Raw bytes / text"}, {"value": "hex", "label": "Hex"}],
                ),
            ],
            fn=_xor,
            tags=["xor", "bitwise", "stream"],
        ),
    ]
