"""Example CipherScope plugin: Polybius Tap Code (5x5 knock cipher, K merged into C)."""

from __future__ import annotations

import re
from typing import Any

from cipherscope.core.types import (
    DataPayload,
    OperationCategory,
    OperationOutput,
    OperationSpec,
    ParamSpec,
)

TAP_GRID = [
    ["A", "B", "C", "D", "E"],
    ["F", "G", "H", "I", "J"],
    ["L", "M", "N", "O", "P"],
    ["Q", "R", "S", "T", "U"],
    ["V", "W", "X", "Y", "Z"],
]
TAP_POS = {TAP_GRID[r][c]: (r + 1, c + 1) for r in range(5) for c in range(5)}
TAP_POS["K"] = TAP_POS["C"]


def _tap_encode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    symbol = (params["symbol"] or ".")[:1]
    use_dots = params["style"] == "dots"
    words = payload.as_text().upper().split()
    enc_words: list[str] = []
    for word in words:
        pairs: list[str] = []
        for ch in word:
            if ch in TAP_POS:
                r, c = TAP_POS[ch]
                if use_dots:
                    pairs.append(f"{symbol * r} {symbol * c}")
                else:
                    pairs.append(f"{r}{c}")
        if pairs:
            enc_words.append("  ".join(pairs) if use_dots else " ".join(pairs))
    sep = " / "
    return OperationOutput(DataPayload.from_text(sep.join(enc_words)))


def _tap_decode(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    text = payload.as_text().strip()
    if not text:
        return OperationOutput(DataPayload.from_text(""))

    words = re.split(r"\s*/\s*", text)
    out_words: list[str] = []
    for word in words:
        # Support numeric "11 23" or dot pairs ". .  .. ..."
        digits = re.findall(r"([1-5])\s*([1-5])", word)
        if digits:
            chars = [TAP_GRID[int(r) - 1][int(c) - 1] for r, c in digits]
            out_words.append("".join(chars))
            continue
        runs = re.findall(r"[^0-9\s/]+", word)
        chars = []
        for i in range(0, len(runs) - 1, 2):
            r = len(runs[i])
            c = len(runs[i + 1])
            if 1 <= r <= 5 and 1 <= c <= 5:
                chars.append(TAP_GRID[r - 1][c - 1])
        out_words.append("".join(chars))
    return OperationOutput(DataPayload.from_text(" ".join(out_words)))


PLUGIN_OPERATIONS = [
    OperationSpec(
        id="plugin_tap_code_encode",
        name="Tap Code Encode (Plugin)",
        name_ru="Tap Code: Кодирование (Плагин)",
        category=OperationCategory.PLUGIN,
        description="Encode letters using the classic 5×5 prisoner's knock (Tap) cipher.",
        description_ru="Кодирование текста классическим 5×5 шифром стуков (Tap Code).",
        params=[
            ParamSpec(
                "style",
                "Output style",
                "Стиль вывода",
                "select",
                "digits",
                options=[{"value": "digits", "label": "Digits (e.g. 23 15)"}, {"value": "dots", "label": "Symbols (e.g. .. ...)"}],
            ),
            ParamSpec("symbol", "Knock symbol", "Символ стука", "text", "."),
        ],
        fn=_tap_encode,
        tags=["tap", "knock", "plugin", "ctf"],
    ),
    OperationSpec(
        id="plugin_tap_code_decode",
        name="Tap Code Decode (Plugin)",
        name_ru="Tap Code: Декодирование (Плагин)",
        category=OperationCategory.PLUGIN,
        description="Decode numeric (11–55) or dot-symbol Tap Code back to English text.",
        description_ru="Декодирование числового (11–55) или символьного Tap Code в текст.",
        params=[],
        fn=_tap_decode,
        tags=["tap", "knock", "plugin", "ctf"],
    ),
]
