"""Advanced classical ciphers: Beaufort, Autokey, Playfair, Columnar, Polybius, Bifid, Hill, Enigma."""

from __future__ import annotations

import math
import re
from typing import Any

from cipherscope.core.alphabets import ALPHABET_OPTIONS, EN, matrix_mod_inv, resolve_alphabet
from cipherscope.core.types import (
    DataPayload,
    OperationCategory,
    OperationError,
    OperationOutput,
    OperationSpec,
    ParamSpec,
)

# ---------------------------------------------------------------------------
# Beaufort (reciprocal: E(x) = D(x) = (k - x) mod m)
# ---------------------------------------------------------------------------


def _beaufort(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    upper = alpha.upper()
    lower = alpha.lower()
    m = len(upper)
    idx_u = {c: i for i, c in enumerate(upper)}
    idx_l = {c: i for i, c in enumerate(lower)}
    key_idx = [idx_u[c] for c in params["key"].upper() if c in idx_u]
    if not key_idx:
        raise OperationError("Beaufort key must contain letters from the selected alphabet.", code="invalid_key")

    out: list[str] = []
    ki = 0
    for ch in payload.as_text():
        if ch in idx_u:
            k = key_idx[ki % len(key_idx)]
            out.append(upper[(k - idx_u[ch]) % m])
            ki += 1
        elif ch in idx_l:
            k = key_idx[ki % len(key_idx)]
            out.append(lower[(k - idx_l[ch]) % m])
            ki += 1
        else:
            out.append(ch)
    return OperationOutput(DataPayload.from_text("".join(out)))


# ---------------------------------------------------------------------------
# Autokey (Vigenere using plaintext stream as running key after primer)
# ---------------------------------------------------------------------------


def _autokey(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    alpha = resolve_alphabet(params["alphabet"], params["custom_alphabet"])
    upper = alpha.upper()
    lower = alpha.lower()
    m = len(upper)
    idx_u = {c: i for i, c in enumerate(upper)}
    idx_l = {c: i for i, c in enumerate(lower)}
    key_stream = [idx_u[c] for c in params["key"].upper() if c in idx_u]
    if not key_stream:
        raise OperationError("Autokey primer must contain letters from the selected alphabet.", code="invalid_key")

    decrypt = params["mode"] == "decrypt"
    out: list[str] = []
    ki = 0
    for ch in payload.as_text():
        if ch in idx_u:
            c_idx = idx_u[ch]
            k = key_stream[ki]
            p_idx = (c_idx - k) % m if decrypt else c_idx
            res_idx = p_idx if decrypt else (c_idx + k) % m
            key_stream.append(p_idx)
            out.append(upper[res_idx])
            ki += 1
        elif ch in idx_l:
            c_idx = idx_l[ch]
            k = key_stream[ki]
            p_idx = (c_idx - k) % m if decrypt else c_idx
            res_idx = p_idx if decrypt else (c_idx + k) % m
            key_stream.append(p_idx)
            out.append(lower[res_idx])
            ki += 1
        else:
            out.append(ch)
    return OperationOutput(DataPayload.from_text("".join(out)))


# ---------------------------------------------------------------------------
# 5x5 Key Square helper (Playfair / Polybius / Bifid)
# ---------------------------------------------------------------------------


def _build_5x5_square(keyword: str) -> tuple[list[list[str]], dict[str, tuple[int, int]]]:
    base = "ABCDEFGHIKLMNOPQRSTUVWXYZ"  # J merged with I
    seen: set[str] = set()
    seq: list[str] = []
    for ch in (keyword.upper() + base):
        if ch == "J":
            ch = "I"
        if ch in base and ch not in seen:
            seen.add(ch)
            seq.append(ch)
    grid = [seq[r * 5 : (r + 1) * 5] for r in range(5)]
    pos = {grid[r][c]: (r, c) for r in range(5) for c in range(5)}
    return grid, pos


# ---------------------------------------------------------------------------
# Playfair
# ---------------------------------------------------------------------------


def _playfair(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    grid, pos = _build_5x5_square(params["key"])
    filler = (params["filler"] or "X").upper()[:1]
    if filler == "J" or filler not in pos:
        filler = "X"
    raw_letters = [
        ("I" if c == "J" else c)
        for c in payload.as_text().upper()
        if "A" <= c <= "Z"
    ]
    if not raw_letters:
        return OperationOutput(DataPayload.from_text(""))

    mode = params["mode"]
    pairs: list[tuple[str, str]] = []
    if mode == "encrypt":
        i = 0
        while i < len(raw_letters):
            a = raw_letters[i]
            if i + 1 < len(raw_letters):
                b = raw_letters[i + 1]
                if a == b:
                    pairs.append((a, filler))
                    i += 1
                else:
                    pairs.append((a, b))
                    i += 2
            else:
                pairs.append((a, filler))
                i += 1
        shift = 1
    else:
        if len(raw_letters) % 2 != 0:
            raw_letters.append(filler)
        pairs = [(raw_letters[i], raw_letters[i + 1]) for i in range(0, len(raw_letters), 2)]
        shift = -1

    out: list[str] = []
    for a, b in pairs:
        r1, c1 = pos[a]
        r2, c2 = pos[b]
        if r1 == r2:
            out.append(grid[r1][(c1 + shift) % 5])
            out.append(grid[r2][(c2 + shift) % 5])
        elif c1 == c2:
            out.append(grid[(r1 + shift) % 5][c1])
            out.append(grid[(r2 + shift) % 5][c2])
        else:
            out.append(grid[r1][c2])
            out.append(grid[r2][c1])
    return OperationOutput(DataPayload.from_text("".join(out)))


# ---------------------------------------------------------------------------
# Columnar Transposition
# ---------------------------------------------------------------------------


def _column_order(key: str) -> list[int]:
    key_clean = key.strip()
    if not key_clean:
        raise OperationError("Columnar transposition key cannot be empty.", code="invalid_key")
    # Support comma/space-separated numeric order like "3,1,4,2"
    if re.fullmatch(r"\d+(?:[\s,]+\d+)+", key_clean):
        nums = [int(x) for x in re.split(r"[\s,]+", key_clean)]
        return [i for i, _ in sorted(enumerate(nums), key=lambda x: (x[1], x[0]))]
    # Standard alphabetical order (stable on ties)
    return [i for i, _ in sorted(enumerate(key_clean.upper()), key=lambda x: (x[1], x[0]))]


def _columnar(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    order = _column_order(params["key"])
    cols = len(order)
    text = payload.as_text()
    pad = params["pad_char"][:1]
    if not text:
        return OperationOutput(DataPayload.from_text(""))

    if params["mode"] == "encrypt":
        if pad and len(text) % cols != 0:
            text += pad * (cols - (len(text) % cols))
        out: list[str] = []
        for col in order:
            out.extend(text[r] for r in range(col, len(text), cols))
        return OperationOutput(DataPayload.from_text("".join(out)))

    n = len(text)
    full_rows = n // cols
    extra = n % cols
    col_lengths = [full_rows + (1 if c < extra else 0) for c in range(cols)]
    columns: list[str] = [""] * cols
    pos = 0
    for col in order:
        clen = col_lengths[col]
        columns[col] = text[pos : pos + clen]
        pos += clen

    out_chars: list[str] = []
    max_rows = full_rows + (1 if extra else 0)
    for r in range(max_rows):
        for c in range(cols):
            if r < len(columns[c]):
                out_chars.append(columns[c][r])
    return OperationOutput(DataPayload.from_text("".join(out_chars)))


# ---------------------------------------------------------------------------
# Polybius Square
# ---------------------------------------------------------------------------


def _polybius(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    grid, pos = _build_5x5_square(params["key"])
    labels = "ABCDE" if params["coords"] == "AE" else "12345"
    text = payload.as_text()

    if params["mode"] == "encode":
        out: list[str] = []
        for ch in text.upper():
            if ch == "J":
                ch = "I"
            if ch in pos:
                r, c = pos[ch]
                out.append(f"{labels[r]}{labels[c]}")
            elif ch == " " and params["preserve_spaces"]:
                out.append("/")
        return OperationOutput(DataPayload.from_text(" ".join(out)))

    label_idx = {ch: i for i, ch in enumerate(labels)}
    # Parse coordinate pairs preserving word slashes
    tokens = re.split(r"(\s+|/)", text.upper())
    out_chars: list[str] = []
    buf: list[int] = []
    for tok in tokens:
        if not tok:
            continue
        if tok == "/":
            out_chars.append(" ")
            continue
        if tok.isspace():
            continue
        for ch in tok:
            if ch in label_idx:
                buf.append(label_idx[ch])
                if len(buf) == 2:
                    out_chars.append(grid[buf[0]][buf[1]])
                    buf.clear()
    return OperationOutput(DataPayload.from_text("".join(out_chars)))


# ---------------------------------------------------------------------------
# Bifid Cipher
# ---------------------------------------------------------------------------


def _bifid(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    grid, pos = _build_5x5_square(params["key"])
    period = int(params["period"])
    letters = [
        ("I" if c == "J" else c)
        for c in payload.as_text().upper()
        if "A" <= c <= "Z"
    ]
    if not letters:
        return OperationOutput(DataPayload.from_text(""))

    chunk_size = period if period > 0 else len(letters)
    out: list[str] = []
    for start in range(0, len(letters), chunk_size):
        chunk = letters[start : start + chunk_size]
        if params["mode"] == "encrypt":
            rows = [pos[c][0] for c in chunk]
            cols = [pos[c][1] for c in chunk]
            combined = rows + cols
            for i in range(0, len(combined), 2):
                out.append(grid[combined[i]][combined[i + 1]])
        else:
            coords: list[int] = []
            for c in chunk:
                r, col = pos[c]
                coords.append(r)
                coords.append(col)
            half = len(chunk)
            rows = coords[:half]
            cols = coords[half:]
            for r, col in zip(rows, cols):
                out.append(grid[r][col])
    return OperationOutput(DataPayload.from_text("".join(out)))


# ---------------------------------------------------------------------------
# Hill Cipher (2x2 or 3x3 mod 26)
# ---------------------------------------------------------------------------


def _parse_hill_matrix(key: str) -> list[list[int]]:
    cleaned = key.strip()
    if not cleaned:
        raise OperationError("Hill key cannot be empty (use 4/9 letters or comma-separated integers).", code="invalid_key")
    # Numeric form: "3,3,2,5" or "3 3 2 5"
    if re.fullmatch(r"-?\d+(?:[\s,;]+-?\d+)+", cleaned):
        nums = [int(x) % 26 for x in re.split(r"[\s,;]+", cleaned)]
    else:
        letters = [c for c in cleaned.upper() if "A" <= c <= "Z"]
        nums = [ord(c) - 65 for c in letters]
    n_sq = len(nums)
    n = int(math.isqrt(n_sq))
    if n not in (2, 3) or n * n != n_sq:
        raise OperationError(
            "Hill key must specify a 2x2 (4 values/letters) or 3x3 (9 values/letters) matrix.",
            code="invalid_matrix",
        )
    return [nums[r * n : (r + 1) * n] for r in range(n)]


def _hill(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    matrix = _parse_hill_matrix(params["key"])
    n = len(matrix)
    # Always verify invertibility so users know immediately if a key cannot be decrypted
    inv_matrix = matrix_mod_inv(matrix, 26)
    active = matrix if params["mode"] == "encrypt" else inv_matrix

    letters = [ord(c) - 65 for c in payload.as_text().upper() if "A" <= c <= "Z"]
    if not letters:
        return OperationOutput(DataPayload.from_text(""))
    pad_val = ord((params["pad_char"] or "X").upper()[:1]) - 65
    if not 0 <= pad_val < 26:
        pad_val = 23  # 'X'
    while len(letters) % n != 0:
        letters.append(pad_val)

    out: list[str] = []
    for i in range(0, len(letters), n):
        vec = letters[i : i + n]
        for r in range(n):
            val = sum(active[r][c] * vec[c] for c in range(n)) % 26
            out.append(EN[val])
    return OperationOutput(DataPayload.from_text("".join(out)))


# ---------------------------------------------------------------------------
# Enigma M3 / Wehrmacht I (historical wirings, authentic double-stepping)
# ---------------------------------------------------------------------------

ENIGMA_ROTORS: dict[str, tuple[str, str]] = {
    "I": ("EKMFLGDQVZNTOWYHXUSPAIBRCJ", "Q"),
    "II": ("AJDKSIRUXBLHWTMCQGZNPYFVOE", "E"),
    "III": ("BDFHJLCPRTXVZNYEIWGAKMUSQO", "V"),
    "IV": ("ESOVPZJAYQUIRHXLNFTGKDCMWB", "J"),
    "V": ("VZBRGITYUPSDNHLXAWMJQOFECK", "Z"),
}

ENIGMA_REFLECTORS: dict[str, str] = {
    "B": "YRUHQSLDPXNGOKMIEBFZCWVJAT",
    "C": "FVPJIAOYEDRZXWGCTKUQSBNMHL",
}


def _parse_plugboard(spec: str) -> dict[int, int]:
    mapping = {i: i for i in range(26)}
    if not spec.strip():
        return mapping
    used: set[int] = set()
    for pair in re.split(r"[\s,;]+", spec.upper().strip()):
        if not pair:
            continue
        if len(pair) != 2 or not pair.isalpha():
            raise OperationError(f"Invalid plugboard pair '{pair}'. Use two-letter pairs like 'AB CD'.", code="invalid_param")
        a, b = ord(pair[0]) - 65, ord(pair[1]) - 65
        if a == b or a in used or b in used:
            raise OperationError(f"Duplicate or self-mapped letter in plugboard pair '{pair}'.", code="invalid_param")
        used.add(a)
        used.add(b)
        mapping[a] = b
        mapping[b] = a
    return mapping


def _parse_rotor_letters(value: str, label: str) -> list[int]:
    letters = [c for c in value.upper() if "A" <= c <= "Z"]
    if len(letters) != 3:
        raise OperationError(f"{label} must contain exactly 3 letters (e.g. 'AAA').", code="invalid_param")
    return [ord(c) - 65 for c in letters]


def _enigma(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    r_names = [params["rotor_left"], params["rotor_middle"], params["rotor_right"]]
    rotors = []
    for name in r_names:
        wiring, notch = ENIGMA_ROTORS[name]
        fwd = [ord(c) - 65 for c in wiring]
        rev = [0] * 26
        for i, v in enumerate(fwd):
            rev[v] = i
        rotors.append((fwd, rev, ord(notch) - 65))

    refl = [ord(c) - 65 for c in ENIGMA_REFLECTORS[params["reflector"]]]
    pos = _parse_rotor_letters(params["positions"], "Positions")
    rings = _parse_rotor_letters(params["rings"], "Ring settings")
    plug = _parse_plugboard(params["plugboard"])
    keep_nonalpha = params["keep_nonalpha"]

    out: list[str] = []
    for ch in payload.as_text():
        up = ch.upper()
        if not ("A" <= up <= "Z"):
            if keep_nonalpha:
                out.append(ch)
            continue

        # Authentic Enigma double-stepping mechanism
        mid_at_notch = pos[1] == rotors[1][2]
        right_at_notch = pos[2] == rotors[2][2]
        if mid_at_notch:
            pos[0] = (pos[0] + 1) % 26
            pos[1] = (pos[1] + 1) % 26
        elif right_at_notch:
            pos[1] = (pos[1] + 1) % 26
        pos[2] = (pos[2] + 1) % 26

        sig = plug[ord(up) - 65]
        # Right -> Middle -> Left
        for idx in (2, 1, 0):
            fwd, _, _ = rotors[idx]
            offset = pos[idx] - rings[idx]
            sig = (fwd[(sig + offset) % 26] - offset) % 26
        # Reflector
        sig = refl[sig]
        # Left -> Middle -> Right
        for idx in (0, 1, 2):
            _, rev, _ = rotors[idx]
            offset = pos[idx] - rings[idx]
            sig = (rev[(sig + offset) % 26] - offset) % 26
        sig = plug[sig]
        out.append(EN[sig])

    return OperationOutput(
        DataPayload.from_text("".join(out)),
        meta={"final_positions": "".join(EN[p] for p in pos)},
    )


def get_advanced_cipher_operations() -> list[OperationSpec]:
    rotor_opts = [{"value": k, "label": f"Rotor {k}"} for k in ("I", "II", "III", "IV", "V")]
    return [
        OperationSpec(
            id="beaufort",
            name="Beaufort Cipher",
            name_ru="Шифр Бофора",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Reciprocal polyalphabetic cipher E(x) = (k - x) mod m.",
            description_ru="Симметричный полиалфавитный шифр E(x) = (k - x) mod m.",
            params=[
                ParamSpec("key", "Key", "Ключ", "text", "FORTIFICATION"),
                ParamSpec("alphabet", "Alphabet", "Алфавит", "select", "EN", options=ALPHABET_OPTIONS),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
            ],
            fn=_beaufort,
            tags=["beaufort", "polyalphabetic", "advanced"],
        ),
        OperationSpec(
            id="autokey",
            name="Autokey Cipher",
            name_ru="Шифр с автоключом",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Vigenère variant that appends plaintext letters to the primer key.",
            description_ru="Вариант шифра Виженера, где ключ дополняется самим открытым текстом.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Primer key", "Начальный ключ", "text", "QUEENLY"),
                ParamSpec("alphabet", "Alphabet", "Алфавит", "select", "EN", options=ALPHABET_OPTIONS),
                ParamSpec("custom_alphabet", "Custom alphabet", "Свой алфавит", "text", ""),
            ],
            fn=_autokey,
            tags=["autokey", "vigenere", "advanced"],
        ),
        OperationSpec(
            id="playfair",
            name="Playfair Cipher",
            name_ru="Шифр Плейфера",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Digraph substitution using a 5×5 key square (J merged into I).",
            description_ru="Биграммный шифр с квадратом 5×5 (J объединяется с I).",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Keyword", "Ключевое слово", "text", "MONARCHY"),
                ParamSpec("filler", "Filler letter", "Символ-заполнитель", "text", "X"),
            ],
            fn=_playfair,
            tags=["playfair", "digraph", "square"],
        ),
        OperationSpec(
            id="columnar_transposition",
            name="Columnar Transposition",
            name_ru="Столбчатая перестановка",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Reorder text columns alphabetically by keyword or explicit numeric order.",
            description_ru="Перестановка столбцов по алфавитному ключу или числовому порядку (напр. 3,1,4,2).",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Key / Order", "Ключ / Порядок", "text", "ZEBRAS"),
                ParamSpec("pad_char", "Pad char (optional)", "Символ дополнения", "text", ""),
            ],
            fn=_columnar,
            tags=["columnar", "transposition", "grid"],
        ),
        OperationSpec(
            id="polybius",
            name="Polybius Square",
            name_ru="Квадрат Полибия",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Encode or decode letters as 5×5 square coordinates (1–5 or A–E).",
            description_ru="Кодирование/декодирование букв координатами квадрата 5×5 (1–5 или A–E).",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decode",
                    options=[{"value": "encode", "label": "Encode"}, {"value": "decode", "label": "Decode"}],
                ),
                ParamSpec("key", "Keyword (optional)", "Ключевое слово", "text", ""),
                ParamSpec(
                    "coords",
                    "Coordinates",
                    "Координаты",
                    "select",
                    "15",
                    options=[{"value": "15", "label": "1–5"}, {"value": "AE", "label": "A–E"}],
                ),
                ParamSpec("preserve_spaces", "Separate words with '/'", "Разделять слова '/'", "boolean", True),
            ],
            fn=_polybius,
            tags=["polybius", "square", "coordinates"],
        ),
        OperationSpec(
            id="bifid",
            name="Bifid Cipher",
            name_ru="Шифр Бифид",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Fractionation cipher combining Polybius coordinates with transposition.",
            description_ru="Шифр фракционирования, сочетающий квадрат Полибия и перестановку.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Keyword", "Ключевое слово", "text", "BGWKZQPNDSIOAXEFCLUMTHYVR"),
                ParamSpec("period", "Period (0 = full text)", "Период (0 = весь текст)", "number", 5, min=0, max=500),
            ],
            fn=_bifid,
            tags=["bifid", "fractionation", "square"],
        ),
        OperationSpec(
            id="hill",
            name="Hill Cipher",
            name_ru="Шифр Хилла",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Linear-algebra matrix cipher (2×2 or 3×3 mod 26). Accepts letters or comma-separated ints.",
            description_ru="Матричный шифр (2×2 или 3×3 mod 26). Ключ: 4/9 букв или числа через запятую.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Matrix key", "Ключ-матрица", "text", "GYBNQKURP", placeholder="e.g. 3,3,2,5 or HILL"),
                ParamSpec("pad_char", "Pad char", "Символ дополнения", "text", "X"),
            ],
            fn=_hill,
            tags=["hill", "matrix", "linear"],
        ),
        OperationSpec(
            id="enigma",
            name="Enigma Machine (M3)",
            name_ru="Машина Энигма (M3)",
            category=OperationCategory.CIPHER_ADVANCED,
            description="Historical Wehrmacht I/M3 Enigma simulator with rotors I–V, reflectors B/C, rings, plugboard, and double-stepping.",
            description_ru="Симулятор Энигмы I/M3: роторы I–V, рефлекторы B/C, кольца, коммутационная панель и двойной шаг.",
            params=[
                ParamSpec("rotor_left", "Left rotor", "Левый ротор", "select", "I", options=rotor_opts),
                ParamSpec("rotor_middle", "Middle rotor", "Средний ротор", "select", "II", options=rotor_opts),
                ParamSpec("rotor_right", "Right rotor", "Правый ротор", "select", "III", options=rotor_opts),
                ParamSpec(
                    "reflector",
                    "Reflector",
                    "Рефлектор",
                    "select",
                    "B",
                    options=[{"value": "B", "label": "UKW-B"}, {"value": "C", "label": "UKW-C"}],
                ),
                ParamSpec("positions", "Start positions (3 letters)", "Начальные позиции", "text", "AAA"),
                ParamSpec("rings", "Ring settings (3 letters)", "Кольца (Ringstellung)", "text", "AAA"),
                ParamSpec("plugboard", "Plugboard pairs", "Коммутационная панель", "text", "", placeholder="e.g. AB CD EF"),
                ParamSpec("keep_nonalpha", "Keep spaces/punctuation", "Сохранять пробелы и знаки", "boolean", True),
            ],
            fn=_enigma,
            tags=["enigma", "rotor", "ww2", "advanced"],
        ),
    ]
