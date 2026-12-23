"""Alphabet presets and modular arithmetic helpers."""

from __future__ import annotations

import math

from cipherscope.core.types import OperationError

EN = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
RU = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
RU32 = "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
ASCII_PRINTABLE = "".join(chr(i) for i in range(33, 127))  # 94 chars: '!'..'~'

ALPHABET_OPTIONS = [
    {"value": "EN", "label": "English (26)"},
    {"value": "RU", "label": "Russian (33, with Ё)"},
    {"value": "RU32", "label": "Russian (32, no Ё)"},
    {"value": "custom", "label": "Custom"},
]


def resolve_alphabet(preset: str = "EN", custom: str = "") -> str:
    p = (preset or "EN").strip().upper()
    if p == "EN":
        return EN
    if p == "RU":
        return RU
    if p == "RU32":
        return RU32
    if p == "ASCII":
        return ASCII_PRINTABLE
    if p == "CUSTOM":
        if not custom:
            raise OperationError("Custom alphabet cannot be empty.", code="invalid_alphabet")
        # Deduplicate while preserving order
        seen: set[str] = set()
        chars = []
        for ch in custom:
            if ch not in seen:
                seen.add(ch)
                chars.append(ch)
        if len(chars) < 2:
            raise OperationError("Custom alphabet must contain at least 2 unique characters.", code="invalid_alphabet")
        return "".join(chars)
    return EN


def mod_inv(a: int, m: int) -> int:
    """Return modular inverse of a mod m, raising OperationError if none exists."""
    a_mod = a % m
    if math.gcd(a_mod, m) != 1:
        raise OperationError(
            f"Value a={a} is not coprime with alphabet length m={m} (gcd={math.gcd(a_mod, m)}).",
            code="not_invertible",
        )
    return pow(a_mod, -1, m)


def _det_2x2(mat: list[list[int]]) -> int:
    return mat[0][0] * mat[1][1] - mat[0][1] * mat[1][0]


def _det_3x3(mat: list[list[int]]) -> int:
    a, b, c = mat[0]
    d, e, f = mat[1]
    g, h, i = mat[2]
    return a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)


def matrix_mod_inv(matrix: list[list[int]], m: int) -> list[list[int]]:
    """Compute modular inverse of a 2x2 or 3x3 integer matrix modulo m."""
    n = len(matrix)
    if n == 2:
        det = _det_2x2(matrix) % m
        inv_det = mod_inv(det, m)
        return [
            [(matrix[1][1] * inv_det) % m, (-matrix[0][1] * inv_det) % m],
            [(-matrix[1][0] * inv_det) % m, (matrix[0][0] * inv_det) % m],
        ]
    if n == 3:
        det = _det_3x3(matrix) % m
        inv_det = mod_inv(det, m)
        cofactors = [[0] * 3 for _ in range(3)]
        for r in range(3):
            for c in range(3):
                minor = [
                    [matrix[i][j] for j in range(3) if j != c]
                    for i in range(3)
                    if i != r
                ]
                sign = 1 if (r + c) % 2 == 0 else -1
                cofactors[r][c] = sign * _det_2x2(minor)
        # Transpose cofactors (adjugate) and multiply by inv_det mod m
        return [
            [(cofactors[c][r] * inv_det) % m for c in range(3)]
            for r in range(3)
        ]
    raise OperationError("Only 2x2 and 3x3 matrices are supported.", code="invalid_matrix")
