"""Encoders and general-purpose data utilities."""

from __future__ import annotations

import base64
import html
import re
import urllib.parse
from typing import Any

from cipherscope.core.alphabets import resolve_alphabet
from cipherscope.core.types import (
    DataPayload,
    OperationCategory,
    OperationError,
    OperationOutput,
    OperationSpec,
    ParamSpec,
)

# Standard International Morse Code (EN) + Digits + Punctuation
MORSE_EN: dict[str, str] = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", "?": "..--..", "'": ".----.", "!": "-.-.--",
    "/": "-..-.", "(": "-.--.", ")": "-.--.-", "&": ".-...", ":": "---...",
    ";": "-.-.-.", "=": "-...-", "+": ".-.-.", "-": "-....-", "_": "..--.-",
    '"': ".-..-.", "$": "...-..-", "@": ".--.-.",
}
MORSE_EN_REV = {v: k for k, v in MORSE_EN.items()}

# Standard Russian Morse Code (Cyrillic)
MORSE_RU: dict[str, str] = {
    "А": ".-", "Б": "-...", "В": ".--", "Г": "--.", "Д": "-..", "Е": ".",
    "Ё": ".", "Ж": "...-", "З": "--..", "И": "..", "Й": ".---", "К": "-.-",
    "Л": ".-..", "М": "--", "Н": "-.", "О": "---", "П": ".--.", "Р": ".-.",
    "С": "...", "Т": "-", "У": "..-", "Ф": "..-.", "Х": "....", "Ц": "-.-.",
    "Ч": "---.", "Ш": "----", "Щ": "--.-", "Ъ": "--.--", "Ы": "-.--",
    "Ь": "-..-", "Э": "..-..", "Ю": "..--", "Я": ".-.-",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    ".": ".-.-.-", ",": "--..--", "?": "..--..", "!": "-.-.--", "-": "-....-",
}
MORSE_RU_REV: dict[str, str] = {}
for _k, _v in MORSE_RU.items():
    if _k == "Ё":
        continue
    MORSE_RU_REV[_v] = _k


def _base64_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    url_safe = params["url_safe"]
    strip_pad = params["strip_padding"]
    encoded = base64.urlsafe_b64encode(payload.raw) if url_safe else base64.b64encode(payload.raw)
    text = encoded.decode("ascii")
    if strip_pad:
        text = text.rstrip("=")
    return OperationOutput(DataPayload.from_text(text))


def _base64_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    url_safe = params["url_safe"]
    lenient = params["lenient"]
    raw_text = re.sub(r"\s+", "", payload.as_text())
    if not raw_text:
        return OperationOutput(DataPayload.from_bytes(b""))
    if lenient:
        rem = len(raw_text) % 4
        if rem:
            raw_text += "=" * (4 - rem)
    try:
        decoded = (
            base64.urlsafe_b64decode(raw_text)
            if url_safe
            else base64.b64decode(raw_text, validate=not lenient)
        )
    except Exception as exc:
        raise OperationError(f"Invalid Base64 input: {exc}", code="invalid_base64") from exc
    return OperationOutput(DataPayload.from_bytes(decoded))


def _base32_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = base64.b32encode(payload.raw).decode("ascii")
    if params["strip_padding"]:
        text = text.rstrip("=")
    return OperationOutput(DataPayload.from_text(text))


def _base32_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    raw_text = re.sub(r"\s+", "", payload.as_text()).upper()
    if not raw_text:
        return OperationOutput(DataPayload.from_bytes(b""))
    if params["lenient"]:
        rem = len(raw_text) % 8
        if rem:
            raw_text += "=" * (8 - rem)
    try:
        decoded = base64.b32decode(raw_text, casefold=True)
    except Exception as exc:
        raise OperationError(f"Invalid Base32 input: {exc}", code="invalid_base32") from exc
    return OperationOutput(DataPayload.from_bytes(decoded))


def _hex_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    delim = params["delimiter"]
    upper = params["uppercase"]
    sep_map = {"none": "", "space": " ", "colon": ":", "0x": " 0x", "bsx": "\\x"}
    sep = sep_map.get(delim, " ")
    if delim == "0x":
        parts = [f"0x{b:02X}" if upper else f"0x{b:02x}" for b in payload.raw]
        text = " ".join(parts)
    elif delim == "bsx":
        parts = [f"\\x{b:02X}" if upper else f"\\x{b:02x}" for b in payload.raw]
        text = "".join(parts)
    else:
        parts = [f"{b:02X}" if upper else f"{b:02x}" for b in payload.raw]
        text = sep.join(parts)
    return OperationOutput(DataPayload.from_text(text))


def _hex_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text()
    # Strip common hex prefixes and delimiters
    cleaned = re.sub(r"(?:0[xX]|\\x|[^0-9a-fA-F])+", "", text)
    if not cleaned:
        return OperationOutput(DataPayload.from_bytes(b""))
    if len(cleaned) % 2 != 0:
        raise OperationError("Hex string must contain an even number of hexadecimal digits.", code="invalid_hex")
    try:
        return OperationOutput(DataPayload.from_bytes(bytes.fromhex(cleaned)))
    except ValueError as exc:
        raise OperationError(f"Invalid Hex input: {exc}", code="invalid_hex") from exc


def _binary_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    sep = " " if params["delimiter"] == "space" else ""
    text = sep.join(f"{b:08b}" for b in payload.raw)
    return OperationOutput(DataPayload.from_text(text))


def _binary_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    cleaned = re.sub(r"[^01]", "", payload.as_text())
    if not cleaned:
        return OperationOutput(DataPayload.from_bytes(b""))
    if len(cleaned) % 8 != 0:
        raise OperationError("Binary input length must be a multiple of 8 bits.", code="invalid_binary")
    out = bytes(int(cleaned[i : i + 8], 2) for i in range(0, len(cleaned), 8))
    return OperationOutput(DataPayload.from_bytes(out))


def _ascii_codes_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    sep = params["delimiter"] or " "
    text = sep.join(str(b) for b in payload.raw)
    return OperationOutput(DataPayload.from_text(text))


def _ascii_codes_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text().strip()
    if not text:
        return OperationOutput(DataPayload.from_bytes(b""))
    tokens = [t for t in re.split(r"[\s,;:\-]+", text) if t]
    out = bytearray()
    for tok in tokens:
        try:
            val = int(tok)
        except ValueError as exc:
            raise OperationError(f"Invalid decimal byte code: '{tok}'.", code="invalid_ascii") from exc
        if not 0 <= val <= 255:
            raise OperationError(f"Byte code out of range (0..255): {val}.", code="invalid_ascii")
        out.append(val)
    return OperationOutput(DataPayload.from_bytes(bytes(out)))


def _unicode_escape_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    fmt = params["format"]
    text = payload.as_text()
    if fmt == "uplus":
        out = " ".join(f"U+{ord(ch):04X}" for ch in text)
    else:
        parts = []
        for ch in text:
            cp = ord(ch)
            if cp <= 0xFFFF:
                parts.append(f"\\u{cp:04x}")
            else:
                parts.append(f"\\U{cp:08x}")
        out = "".join(parts)
    return OperationOutput(DataPayload.from_text(out))


def _unicode_escape_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text()
    if not text:
        return OperationOutput(DataPayload.from_text(""))
    # Handle U+XXXX tokens (consume single separator space between adjacent U+ tokens)
    if re.search(r"U\+[0-9a-fA-F]{4,6}", text):
        parts = re.findall(r"U\+([0-9a-fA-F]{4,6})", text)
        if re.fullmatch(r"(?:\s*U\+[0-9a-fA-F]{4,6}\s*)+", text):
            return OperationOutput(DataPayload.from_text("".join(chr(int(h, 16)) for h in parts)))
        text = re.sub(r"U\+([0-9a-fA-F]{4,6})", lambda m: chr(int(m.group(1), 16)), text)

    # Handle \uXXXX and \UXXXXXXXX without eval
    def repl_esc(m: re.Match[str]) -> str:
        hex_code = m.group(1) or m.group(2)
        cp = int(hex_code, 16)
        if cp > 0x10FFFF:
            raise OperationError(f"Invalid Unicode code point: U+{hex_code}", code="invalid_unicode")
        return chr(cp)

    text = re.sub(r"\\U([0-9a-fA-F]{8})|\\u([0-9a-fA-F]{4})", repl_esc, text)
    return OperationOutput(DataPayload.from_text(text))


def _url_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text()
    safe = "" if params["encode_all"] else "/:?&=#"
    if params["plus_spaces"]:
        return OperationOutput(DataPayload.from_text(urllib.parse.quote_plus(text, safe=safe)))
    return OperationOutput(DataPayload.from_text(urllib.parse.quote(text, safe=safe)))


def _url_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text()
    if params["plus_spaces"]:
        return OperationOutput(DataPayload.from_text(urllib.parse.unquote_plus(text)))
    return OperationOutput(DataPayload.from_text(urllib.parse.unquote(text)))


def _morse_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = MORSE_RU if params["language"] == "RU" else MORSE_EN
    dot = params["dot"] or "."
    dash = params["dash"] or "-"
    char_sep = params["char_sep"] if params["char_sep"] != "" else " "
    word_sep = params["word_sep"] if params["word_sep"] != "" else " / "

    text = payload.as_text().upper()
    words = text.split()
    encoded_words: list[str] = []
    for word in words:
        symbols: list[str] = []
        for ch in word:
            code = table.get(ch)
            if code:
                symbols.append(code.replace(".", dot).replace("-", dash))
        if symbols:
            encoded_words.append(char_sep.join(symbols))
    return OperationOutput(DataPayload.from_text(word_sep.join(encoded_words)))


def _morse_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = MORSE_RU_REV if params["language"] == "RU" else MORSE_EN_REV
    dot = params["dot"] or "."
    dash = params["dash"] or "-"
    text = payload.as_text().strip()
    if not text:
        return OperationOutput(DataPayload.from_text(""))

    # Normalize custom dot/dash
    norm = text
    if dot != ".":
        norm = norm.replace(dot, ".")
    if dash != "-":
        norm = norm.replace(dash, "-")

    words = re.split(r"\s*/\s*|\s{3,}|\n+", norm)
    decoded_words: list[str] = []
    for word in words:
        tokens = [t for t in word.strip().split() if t]
        if not tokens:
            continue
        chars = [table.get(tok, "?") for tok in tokens]
        decoded_words.append("".join(chars))
    return OperationOutput(DataPayload.from_text(" ".join(decoded_words)))


def _html_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text()
    if params["numeric_all"]:
        return OperationOutput(DataPayload.from_text("".join(f"&#{ord(c)};" for c in text)))
    return OperationOutput(DataPayload.from_text(html.escape(text, quote=True)))


def _html_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    return OperationOutput(DataPayload.from_text(html.unescape(payload.as_text())))


def _reverse_text(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    mode = params["mode"]
    if mode == "bytes":
        return OperationOutput(DataPayload.from_bytes(payload.raw[::-1]))
    text = payload.as_text()
    if mode == "words":
        return OperationOutput(DataPayload.from_text(" ".join(text.split(" ")[::-1])))
    if mode == "lines":
        return OperationOutput(DataPayload.from_text("\n".join(text.splitlines()[::-1])))
    return OperationOutput(DataPayload.from_text(text[::-1]))


def _case_transform(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    mode = params["mode"]
    text = payload.as_text()
    if mode == "upper":
        out = text.upper()
    elif mode == "lower":
        out = text.lower()
    elif mode == "title":
        out = text.title()
    else:
        out = text.swapcase()
    return OperationOutput(DataPayload.from_text(out))


def _strip_filter(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    mode = params["mode"]
    text = payload.as_text()
    if mode == "whitespace":
        out = re.sub(r"\s+", "", text)
    elif mode == "digits_only":
        out = "".join(c for c in text if c.isdigit())
    elif mode == "keep_alphabet":
        alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
        allowed = set(alpha.upper()) | set(alpha.lower())
        out = "".join(c for c in text if c in allowed)
    elif mode == "remove_chars":
        remove = set(params["chars"])
        out = "".join(c for c in text if c not in remove)
    else:
        out = text.strip()
    return OperationOutput(DataPayload.from_text(out))


def get_encoder_operations() -> list[OperationSpec]:
    return [
        OperationSpec(
            id="base64_encode",
            name="To Base64",
            name_ru="В Base64",
            category=OperationCategory.ENCODER,
            description="Encode data bytes as Base64 text.",
            description_ru="Кодировать байты данных в Base64.",
            params=[
                ParamSpec("url_safe", "URL-safe alphabet", "URL-безопасный алфавит", "boolean", False),
                ParamSpec("strip_padding", "Strip '=' padding", "Убрать '=' дополнение", "boolean", False),
            ],
            fn=_base64_encode,
            tags=["b64", "encode", "base64"],
        ),
        OperationSpec(
            id="base64_decode",
            name="From Base64",
            name_ru="Из Base64",
            category=OperationCategory.ENCODER,
            description="Decode Base64 text back into raw bytes.",
            description_ru="Декодировать строку Base64 в байты.",
            params=[
                ParamSpec("url_safe", "URL-safe alphabet", "URL-безопасный алфавит", "boolean", False),
                ParamSpec("lenient", "Lenient padding/whitespace", "Мягкий режим (пробелы/'=')", "boolean", True),
            ],
            fn=_base64_decode,
            tags=["b64", "decode", "base64"],
        ),
        OperationSpec(
            id="base32_encode",
            name="To Base32",
            name_ru="В Base32",
            category=OperationCategory.ENCODER,
            description="Encode data bytes using RFC 4648 Base32.",
            description_ru="Кодировать данные в Base32 (RFC 4648).",
            params=[
                ParamSpec("strip_padding", "Strip '=' padding", "Убрать '=' дополнение", "boolean", False),
            ],
            fn=_base32_encode,
            tags=["b32", "base32", "encode"],
        ),
        OperationSpec(
            id="base32_decode",
            name="From Base32",
            name_ru="Из Base32",
            category=OperationCategory.ENCODER,
            description="Decode Base32 text back into raw bytes.",
            description_ru="Декодировать строку Base32 в байты.",
            params=[
                ParamSpec("lenient", "Auto-pad '='", "Автодополнение '='", "boolean", True),
            ],
            fn=_base32_decode,
            tags=["b32", "base32", "decode"],
        ),
        OperationSpec(
            id="hex_encode",
            name="To Hex",
            name_ru="В Hex",
            category=OperationCategory.ENCODER,
            description="Convert bytes to hexadecimal representation.",
            description_ru="Преобразовать байты в шестнадцатеричную строку.",
            params=[
                ParamSpec(
                    "delimiter",
                    "Delimiter",
                    "Разделитель",
                    "select",
                    "space",
                    options=[
                        {"value": "space", "label": "Space"},
                        {"value": "none", "label": "None"},
                        {"value": "colon", "label": "Colon (:)"},
                        {"value": "0x", "label": "0x prefix"},
                        {"value": "bsx", "label": "\\x prefix"},
                    ],
                ),
                ParamSpec("uppercase", "Uppercase", "Верхний регистр", "boolean", False),
            ],
            fn=_hex_encode,
            tags=["hex", "hexadecimal", "encode"],
        ),
        OperationSpec(
            id="hex_decode",
            name="From Hex",
            name_ru="Из Hex",
            category=OperationCategory.ENCODER,
            description="Convert hexadecimal bytes (ignores spaces, 0x, \\x, :) to raw bytes.",
            description_ru="Декодировать Hex-строку (игнорируя пробелы, 0x, \\x, :) в байты.",
            params=[],
            fn=_hex_decode,
            tags=["hex", "hexadecimal", "decode"],
        ),
        OperationSpec(
            id="binary_encode",
            name="To Binary",
            name_ru="В Binary (0/1)",
            category=OperationCategory.ENCODER,
            description="Represent bytes as 8-bit binary strings.",
            description_ru="Представить байты как 8-битные двоичные числа.",
            params=[
                ParamSpec(
                    "delimiter",
                    "Delimiter",
                    "Разделитель",
                    "select",
                    "space",
                    options=[{"value": "space", "label": "Space"}, {"value": "none", "label": "None"}],
                )
            ],
            fn=_binary_encode,
            tags=["bin", "binary", "bits"],
        ),
        OperationSpec(
            id="binary_decode",
            name="From Binary",
            name_ru="Из Binary (0/1)",
            category=OperationCategory.ENCODER,
            description="Decode 8-bit binary strings back to raw bytes.",
            description_ru="Декодировать 8-битную двоичную строку в байты.",
            params=[],
            fn=_binary_decode,
            tags=["bin", "binary", "bits"],
        ),
        OperationSpec(
            id="ascii_codes_encode",
            name="To Decimal / ASCII Codes",
            name_ru="В десятичные коды ASCII",
            category=OperationCategory.ENCODER,
            description="Convert bytes to decimal byte values (0–255).",
            description_ru="Преобразовать байты в десятичные коды (0–255).",
            params=[ParamSpec("delimiter", "Delimiter", "Разделитель", "text", " ")],
            fn=_ascii_codes_encode,
            tags=["ascii", "decimal", "charcode"],
        ),
        OperationSpec(
            id="ascii_codes_decode",
            name="From Decimal / ASCII Codes",
            name_ru="Из десятичных кодов ASCII",
            category=OperationCategory.ENCODER,
            description="Convert space/comma-separated decimal byte codes back to bytes.",
            description_ru="Преобразовать десятичные коды байтов обратно в данные.",
            params=[],
            fn=_ascii_codes_decode,
            tags=["ascii", "decimal", "charcode"],
        ),
        OperationSpec(
            id="unicode_escape_encode",
            name="To Unicode Escapes",
            name_ru="В Unicode Escape",
            category=OperationCategory.ENCODER,
            description="Convert text to \\uXXXX or U+XXXX sequences.",
            description_ru="Кодировать текст в последовательности \\uXXXX или U+XXXX.",
            params=[
                ParamSpec(
                    "format",
                    "Format",
                    "Формат",
                    "select",
                    "escape",
                    options=[
                        {"value": "escape", "label": "\\uXXXX"},
                        {"value": "uplus", "label": "U+XXXX"},
                    ],
                )
            ],
            fn=_unicode_escape_encode,
            tags=["unicode", "utf", "escape"],
        ),
        OperationSpec(
            id="unicode_escape_decode",
            name="From Unicode Escapes",
            name_ru="Из Unicode Escape",
            category=OperationCategory.ENCODER,
            description="Decode \\uXXXX, \\UXXXXXXXX, and U+XXXX sequences.",
            description_ru="Декодировать последовательности \\uXXXX, \\UXXXXXXXX и U+XXXX.",
            params=[],
            fn=_unicode_escape_decode,
            tags=["unicode", "utf", "escape"],
        ),
        OperationSpec(
            id="url_encode",
            name="URL Encode",
            name_ru="URL кодирование",
            category=OperationCategory.ENCODER,
            description="Percent-encode text for safe use in URLs.",
            description_ru="Кодировать текст в процентный формат URL.",
            params=[
                ParamSpec("encode_all", "Encode reserved chars too", "Кодировать и спецсимволы", "boolean", False),
                ParamSpec("plus_spaces", "Spaces as '+'", "Пробелы как '+'", "boolean", False),
            ],
            fn=_url_encode,
            tags=["url", "percent", "uri"],
        ),
        OperationSpec(
            id="url_decode",
            name="URL Decode",
            name_ru="URL декодирование",
            category=OperationCategory.ENCODER,
            description="Decode percent-encoded URL text.",
            description_ru="Декодировать строку из процентного формата URL.",
            params=[
                ParamSpec("plus_spaces", "Treat '+' as space", "Считать '+' пробелом", "boolean", False),
            ],
            fn=_url_decode,
            tags=["url", "percent", "uri"],
        ),
        OperationSpec(
            id="morse_encode",
            name="To Morse Code",
            name_ru="В азбуку Морзе",
            category=OperationCategory.ENCODER,
            description="Encode English or Russian text into Morse code.",
            description_ru="Кодировать английский или русский текст в азбуку Морзе.",
            params=[
                ParamSpec(
                    "language",
                    "Alphabet",
                    "Алфавит",
                    "select",
                    "EN",
                    options=[{"value": "EN", "label": "English"}, {"value": "RU", "label": "Russian"}],
                ),
                ParamSpec("dot", "Dot symbol", "Символ точки", "text", "."),
                ParamSpec("dash", "Dash symbol", "Символ тире", "text", "-"),
                ParamSpec("char_sep", "Char separator", "Разделитель букв", "text", " "),
                ParamSpec("word_sep", "Word separator", "Разделитель слов", "text", " / "),
            ],
            fn=_morse_encode,
            tags=["morse", "telegraph"],
        ),
        OperationSpec(
            id="morse_decode",
            name="From Morse Code",
            name_ru="Из азбуки Морзе",
            category=OperationCategory.ENCODER,
            description="Decode English or Russian Morse code into text.",
            description_ru="Декодировать азбуку Морзе (EN/RU) в текст.",
            params=[
                ParamSpec(
                    "language",
                    "Alphabet",
                    "Алфавит",
                    "select",
                    "EN",
                    options=[{"value": "EN", "label": "English"}, {"value": "RU", "label": "Russian"}],
                ),
                ParamSpec("dot", "Dot symbol", "Символ точки", "text", "."),
                ParamSpec("dash", "Dash symbol", "Символ тире", "text", "-"),
            ],
            fn=_morse_decode,
            tags=["morse", "telegraph"],
        ),
        OperationSpec(
            id="html_entities_encode",
            name="To HTML Entities",
            name_ru="В HTML-сущности",
            category=OperationCategory.ENCODER,
            description="Escape characters as HTML entities.",
            description_ru="Экранировать символы в HTML-сущности.",
            params=[
                ParamSpec("numeric_all", "Numeric entity for all chars", "Числовые сущности для всех", "boolean", False),
            ],
            fn=_html_encode,
            tags=["html", "entity", "escape"],
        ),
        OperationSpec(
            id="html_entities_decode",
            name="From HTML Entities",
            name_ru="Из HTML-сущностей",
            category=OperationCategory.ENCODER,
            description="Unescape named and numeric HTML entities.",
            description_ru="Декодировать именованные и числовые HTML-сущности.",
            params=[],
            fn=_html_decode,
            tags=["html", "entity", "unescape"],
        ),
        OperationSpec(
            id="reverse_text",
            name="Reverse",
            name_ru="Развернуть",
            category=OperationCategory.UTILITY,
            description="Reverse characters, bytes, words, or lines.",
            description_ru="Развернуть символы, байты, слова или строки.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "chars",
                    options=[
                        {"value": "chars", "label": "Characters"},
                        {"value": "bytes", "label": "Bytes"},
                        {"value": "words", "label": "Words"},
                        {"value": "lines", "label": "Lines"},
                    ],
                )
            ],
            fn=_reverse_text,
            tags=["reverse", "flip", "utility"],
        ),
        OperationSpec(
            id="case_transform",
            name="Change Case",
            name_ru="Регистр текста",
            category=OperationCategory.UTILITY,
            description="Convert text case (upper, lower, title, swap).",
            description_ru="Изменить регистр (верхний, нижний, заглавные, инверсия).",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "upper",
                    options=[
                        {"value": "upper", "label": "UPPERCASE"},
                        {"value": "lower", "label": "lowercase"},
                        {"value": "title", "label": "Title Case"},
                        {"value": "swap", "label": "sWAP cASE"},
                    ],
                )
            ],
            fn=_case_transform,
            tags=["case", "upper", "lower"],
        ),
        OperationSpec(
            id="strip_filter",
            name="Filter / Strip",
            name_ru="Фильтр / Очистка",
            category=OperationCategory.UTILITY,
            description="Strip whitespace, remove selected characters, or keep only alphabet letters.",
            description_ru="Удалить пробелы, выбранные символы или оставить только буквы алфавита.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "whitespace",
                    options=[
                        {"value": "whitespace", "label": "Remove all whitespace"},
                        {"value": "trim", "label": "Trim edges"},
                        {"value": "digits_only", "label": "Keep digits only"},
                        {"value": "keep_alphabet", "label": "Keep alphabet only"},
                        {"value": "remove_chars", "label": "Remove listed chars"},
                    ],
                ),
                ParamSpec(
                    "alphabet",
                    "Alphabet (keep mode)",
                    "Алфавит",
                    "select",
                    "EN",
                    options=[
                        {"value": "EN", "label": "English (26)"},
                        {"value": "RU", "label": "Russian (33)"},
                        {"value": "custom", "label": "Custom"},
                    ],
                ),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
                ParamSpec("chars", "Chars to remove", "Удалить символы", "text", ""),
            ],
            fn=_strip_filter,
            reversible=False,
            tags=["strip", "filter", "clean"],
        ),
    ]
