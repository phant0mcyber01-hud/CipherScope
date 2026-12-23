"""Classical ciphers: Caesar, ROT13/47, Atbash, Affine, Vigenere, Rail Fence, Substitution, XOR."""

from __future__ import annotations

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


def _alpha_map_transform(text: str, alpha: str, mapper) -> str:
    upper = alpha.upper()
    lower = alpha.lower()
    idx_u = {ch: i for i, ch in enumerate(upper)}
    idx_l = {ch: i for i, ch in enumerate(lower)}
    out: list[str] = []
    for ch in text:
        if ch in idx_u:
            out.append(upper[mapper(idx_u[ch])])
        elif ch in idx_l:
            out.append(lower[mapper(idx_l[ch])])
        else:
            out.append(ch)
    return "".join(out)


def _parse_key_bytes(key: str, fmt: str) -> bytes:
    if fmt == "hex":
        cleaned = re.sub(r"(?:0[xX]|\\x|[^0-9a-fA-F])+", "", key)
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
    m = len(alpha)
    shift = int(params["shift"])
    if params["mode"] == "decrypt":
        shift = -shift
    out = _alpha_map_transform(payload.as_text(), alpha, lambda i: (i + shift) % m)
    return OperationOutput(DataPayload.from_text(out))


def _rot13(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    out = _alpha_map_transform(payload.as_text(), EN, lambda i: (i + 13) % 26)
    return OperationOutput(DataPayload.from_text(out))


def _rot47(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text()
    chars = []
    for ch in text:
        code = ord(ch)
        if 33 <= code <= 126:
            chars.append(chr(33 + ((code - 33 + 47) % 94)))
        else:
            chars.append(ch)
    return OperationOutput(DataPayload.from_text("".join(chars)))


def _atbash(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    m = len(alpha)
    out = _alpha_map_transform(payload.as_text(), alpha, lambda i: (m - 1) - i)
    return OperationOutput(DataPayload.from_text(out))


def _affine(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    m = len(alpha)
    a = int(params["a"])
    b = int(params["b"])
    # Validate coprimality for both encrypt and decrypt
    a_inv = mod_inv(a, m)
    if params["mode"] == "encrypt":
        out = _alpha_map_transform(payload.as_text(), alpha, lambda i: (a * i + b) % m)
    else:
        out = _alpha_map_transform(payload.as_text(), alpha, lambda i: (a_inv * (i - b)) % m)
    return OperationOutput(DataPayload.from_text(out))


def _vigenere(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    upper = alpha.upper()
    lower = alpha.lower()
    m = len(upper)
    idx_u = {ch: i for i, ch in enumerate(upper)}
    idx_l = {ch: i for i, ch in enumerate(lower)}

    key_indices = [idx_u[ch] for ch in params["key"].upper() if ch in idx_u]
    if not key_indices:
        raise OperationError("Vigenère key must contain at least one letter from the selected alphabet.", code="invalid_key")

    decrypt = params["mode"] == "decrypt"
    out: list[str] = []
    ki = 0
    for ch in payload.as_text():
        if ch in idx_u:
            k = key_indices[ki % len(key_indices)]
            idx = (idx_u[ch] - k) % m if decrypt else (idx_u[ch] + k) % m
            out.append(upper[idx])
            ki += 1
        elif ch in idx_l:
            k = key_indices[ki % len(key_indices)]
            idx = (idx_l[ch] - k) % m if decrypt else (idx_l[ch] + k) % m
            out.append(lower[idx])
            ki += 1
        else:
            out.append(ch)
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
        mapping_u = dict(zip(plain_upper, sub_upper))
        mapping_l = dict(zip(plain_lower, sub_lower))
    else:
        mapping_u = dict(zip(sub_upper, plain_upper))
        mapping_l = dict(zip(sub_lower, plain_lower))

    out = "".join(mapping_u.get(c, mapping_l.get(c, c)) for c in payload.as_text())
    return OperationOutput(
        DataPayload.from_text(out),
        meta={"substitution_alphabet": sub_upper},
    )


def _xor(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    key_bytes = _parse_key_bytes(params["key"], params["key_format"])
    in_fmt = params["input_format"]
    out_fmt = params["output_format"]

    if in_fmt == "hex":
        cleaned = re.sub(r"(?:0[xX]|\\x|[^0-9a-fA-F])+", "", payload.as_text())
        if len(cleaned) % 2 != 0:
            raise OperationError("Hex input must have an even number of hex digits.", code="invalid_hex")
        data = bytes.fromhex(cleaned) if cleaned else b""
    else:
        data = payload.raw

    klen = len(key_bytes)
    result = bytes(b ^ key_bytes[i % klen] for i, b in enumerate(data))

    if out_fmt == "hex":
        return OperationOutput(DataPayload.from_text(" ".join(f"{b:02x}" for b in result)))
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
