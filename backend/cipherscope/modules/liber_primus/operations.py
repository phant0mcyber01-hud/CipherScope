"""CipherScope operations exposing Liber Primus / Gematria Primus tools."""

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
from cipherscope.modules.liber_primus.gematria import (
    generate_primes,
    is_prime,
    load_table,
)


def _lp_runes_to_latin(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = load_table(params["custom_table"])
    out = table.runes_to_latin(payload.as_text(), word_sep=params["word_sep"] or " ")
    return OperationOutput(DataPayload.from_text(out))


def _lp_latin_to_runes(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = load_table(params["custom_table"])
    out = table.latin_to_runes(payload.as_text(), word_sep=params["word_sep"])
    return OperationOutput(DataPayload.from_text(out))


def _lp_gematria_values(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = load_table(params["custom_table"])
    text = payload.as_text()
    # Split into words on whitespace / Cicada dots
    raw_words = [w for w in re.split(r"[\s•⊹.\-/]+", text) if w]
    lines: list[str] = []
    total_sum = 0
    word_sums: list[int] = []

    for word in raw_words:
        vals: list[tuple[str, str, int]] = []
        for ch in word:
            norm = table.normalize_rune(ch)
            entry = table.by_rune.get(norm)
            if entry:
                vals.append((entry.rune, entry.latin, entry.prime))
        if not vals:
            continue
        wsum = sum(v[2] for v in vals)
        total_sum += wsum
        word_sums.append(wsum)
        prime_tag = " [PRIME]" if is_prime(wsum) else ""
        detail = " + ".join(f"{r}({lat})={p}" for r, lat, p in vals)
        lines.append(f"{''.join(v[0] for v in vals)} -> {detail} = {wsum}{prime_tag}")

    summary = f"Total Gematria Sum: {total_sum} ({'PRIME' if is_prime(total_sum) else 'composite'})"
    if lines:
        out = summary + "\n" + "\n".join(lines)
    else:
        out = "No Gematria Primus runes found in input."
    return OperationOutput(
        DataPayload.from_text(out),
        meta={"total_sum": total_sum, "total_is_prime": is_prime(total_sum), "word_sums": word_sums},
    )


def _lp_rune_atbash(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = load_table(params["custom_table"])
    m = table.size
    out: list[str] = []
    for ch in payload.as_text():
        idx = table.rune_to_index(ch)
        if idx is None:
            out.append(ch)
        else:
            out.append(table.by_index[(m - 1) - idx].rune)
    return OperationOutput(DataPayload.from_text("".join(out)))


def _lp_rune_shift(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = load_table(params["custom_table"])
    m = table.size
    shift = int(params["shift"])
    if params["mode"] == "decrypt":
        shift = -shift
    out: list[str] = []
    for ch in payload.as_text():
        idx = table.rune_to_index(ch)
        if idx is None:
            out.append(ch)
        else:
            out.append(table.by_index[(idx + shift) % m].rune)
    return OperationOutput(DataPayload.from_text("".join(out)))


def _lp_rune_vigenere(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = load_table(params["custom_table"])
    m = table.size
    key_indices = table.parse_key_indices(params["key"])
    decrypt = params["mode"] == "decrypt"
    skip_chars = {table.normalize_rune(c) for c in params["skip_runes"]}

    out: list[str] = []
    ki = 0
    for ch in payload.as_text():
        norm = table.normalize_rune(ch)
        idx = table.rune_to_index(norm)
        if idx is None:
            out.append(ch)
            continue
        if norm in skip_chars:
            out.append(norm)
            continue
        k = key_indices[ki % len(key_indices)]
        new_idx = (idx - k) % m if decrypt else (idx + k) % m
        out.append(table.by_index[new_idx].rune)
        ki += 1
    return OperationOutput(DataPayload.from_text("".join(out)))


def _lp_prime_totient_shift(payload: DataPayload, params: dict[str, Any]) -> OperationOutput:
    table = load_table(params["custom_table"])
    m = table.size
    text = payload.as_text()
    offset = max(0, int(params["prime_offset"]))
    use_totient = params["formula"] == "totient"
    decrypt = params["mode"] == "decrypt"
    skip_chars = {table.normalize_rune(c) for c in params["skip_runes"]}

    rune_count = sum(1 for c in text if table.rune_to_index(c) is not None)
    primes = generate_primes(offset + rune_count + 1)

    out: list[str] = []
    pi = offset
    for ch in text:
        norm = table.normalize_rune(ch)
        idx = table.rune_to_index(norm)
        if idx is None:
            out.append(ch)
            continue
        if norm in skip_chars:
            out.append(norm)
            continue
        p = primes[pi]
        shift = (p - 1) if use_totient else p
        new_idx = (idx - shift) % m if decrypt else (idx + shift) % m
        out.append(table.by_index[new_idx].rune)
        pi += 1

    return OperationOutput(
        DataPayload.from_text("".join(out)),
        meta={"formula": params["formula"], "prime_offset": offset, "runes_shifted": pi - offset},
    )


def get_liber_primus_operations() -> list[OperationSpec]:
    custom_param = ParamSpec(
        "custom_table",
        "Custom rune table JSON (optional)",
        "Своя таблица рун JSON (опц.)",
        "textarea",
        "",
        placeholder='[{"rune":"ᚠ","latin":"F","prime":2}, ...]',
    )
    return [
        OperationSpec(
            id="lp_runes_to_latin",
            name="Liber Primus: Runes → Latin",
            name_ru="Liber Primus: Руны → Латиница",
            category=OperationCategory.LIBER_PRIMUS,
            description="Transliterate Anglo-Saxon runes using the 29-rune Gematria Primus.",
            description_ru="Транслитерация англо-саксонских рун по таблице Gematria Primus (29 рун).",
            params=[ParamSpec("word_sep", "Word separator", "Разделитель слов", "text", " "), custom_param],
            fn=_lp_runes_to_latin,
            tags=["cicada", "liber primus", "runes", "gematria"],
        ),
        OperationSpec(
            id="lp_latin_to_runes",
            name="Liber Primus: Latin → Runes",
            name_ru="Liber Primus: Латиница → Руны",
            category=OperationCategory.LIBER_PRIMUS,
            description="Convert English text to Gematria Primus runes using greedy digraph matching (ING, TH, EO, OE, AE, IA, EA).",
            description_ru="Перевод латиницы в руны Gematria Primus (с учётом диграфов ING, TH, EO, OE, AE, IA, EA).",
            params=[ParamSpec("word_sep", "Word separator", "Разделитель слов", "text", "•"), custom_param],
            fn=_lp_latin_to_runes,
            tags=["cicada", "liber primus", "runes", "gematria"],
        ),
        OperationSpec(
            id="lp_gematria_values",
            name="Liber Primus: Gematria Prime Sum",
            name_ru="Liber Primus: Сумма гематрии",
            category=OperationCategory.LIBER_PRIMUS,
            description="Inspect prime values per rune, per-word sums, total sum, and primality checks.",
            description_ru="Расчёт простых чисел рун, сумм по словам, общей суммы и проверки на простоту.",
            params=[custom_param],
            fn=_lp_gematria_values,
            reversible=False,
            tags=["cicada", "liber primus", "prime", "gematria"],
        ),
        OperationSpec(
            id="lp_rune_atbash",
            name="Liber Primus: Rune Atbash",
            name_ru="Liber Primus: Атбаш рун",
            category=OperationCategory.LIBER_PRIMUS,
            description="Mirror each rune across the 29-rune Gematria Primus alphabet (i → 28 − i).",
            description_ru="Зеркальное отражение каждой руны в алфавите Gematria Primus (i → 28 − i).",
            params=[custom_param],
            fn=_lp_rune_atbash,
            tags=["cicada", "liber primus", "atbash", "runes"],
        ),
        OperationSpec(
            id="lp_rune_shift",
            name="Liber Primus: Rune Caesar Shift",
            name_ru="Liber Primus: Сдвиг рун (Цезарь)",
            category=OperationCategory.LIBER_PRIMUS,
            description="Shift rune indices modulo 29 inside Gematria Primus.",
            description_ru="Сдвиг индексов рун по модулю 29 в Gematria Primus.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("shift", "Shift", "Сдвиг", "number", 3, min=-29, max=29),
                custom_param,
            ],
            fn=_lp_rune_shift,
            tags=["cicada", "liber primus", "caesar", "runes"],
        ),
        OperationSpec(
            id="lp_rune_vigenere",
            name="Liber Primus: Rune Vigenère",
            name_ru="Liber Primus: Виженер для рун",
            category=OperationCategory.LIBER_PRIMUS,
            description="Vigenère cipher mod 29 using a rune or Latin key, with optional skip-runes (e.g. ᚠ).",
            description_ru="Шифр Виженера mod 29 (рунный или латинский ключ) с опцией пропуска рун (напр. ᚠ).",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec("key", "Key (runes or Latin)", "Ключ (руны или латиница)", "text", "DIVINITY"),
                ParamSpec("skip_runes", "Skip runes (e.g. ᚠ)", "Пропускать руны (напр. ᚠ)", "text", ""),
                custom_param,
            ],
            fn=_lp_rune_vigenere,
            tags=["cicada", "liber primus", "vigenere", "runes"],
        ),
        OperationSpec(
            id="lp_prime_totient_shift",
            name="Liber Primus: Prime / Totient Shift",
            name_ru="Liber Primus: Сдвиг по простым / φ(p)",
            category=OperationCategory.LIBER_PRIMUS,
            description="Shift the i-th rune by ±p_i or ±φ(p_i) = ±(p_i − 1), reproducing classic Liber Primus decryption.",
            description_ru="Сдвиг i-й руны на ±p_i или ±φ(p_i) = ±(p_i − 1), воспроизводящий известные шаги Liber Primus.",
            params=[
                ParamSpec(
                    "mode",
                    "Mode",
                    "Режим",
                    "select",
                    "decrypt",
                    options=[{"value": "encrypt", "label": "Encrypt"}, {"value": "decrypt", "label": "Decrypt"}],
                ),
                ParamSpec(
                    "formula",
                    "Formula",
                    "Формула",
                    "select",
                    "totient",
                    options=[
                        {"value": "totient", "label": "φ(p_i) = p_i − 1"},
                        {"value": "prime", "label": "p_i (prime)"},
                    ],
                ),
                ParamSpec("prime_offset", "Prime index offset", "Смещение индекса простого", "number", 0, min=0, max=1000),
                ParamSpec("skip_runes", "Skip runes (e.g. ᚠ)", "Пропускать руны (напр. ᚠ)", "text", ""),
                custom_param,
            ],
            fn=_lp_prime_totient_shift,
            tags=["cicada", "liber primus", "totient", "euler", "prime"],
        ),
    ]
