"""Heuristic auto-detection of encodings, ciphers, languages, and runes."""

from __future__ import annotations

import base64
import re
from typing import Any

from cipherscope.analysis.freq_tables import EN_FREQ, RU_FREQ
from cipherscope.analysis.stats import chi_squared, index_of_coincidence, shannon_entropy_bytes
from cipherscope.core.alphabets import EN, RU
from cipherscope.core.types import DataPayload
from cipherscope.modules.liber_primus.gematria import count_runes


def detect_input(payload: DataPayload) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    raw = payload.raw
    if not raw:
        return []

    entropy = shannon_entropy_bytes(raw)
    if payload.is_binary():
        if entropy > 7.2:
            results.append({
                "kind": "high_entropy_binary",
                "label": "High-entropy binary / encrypted data",
                "label_ru": "Бинарные данные высокой энтропии (возможно шифротекст/сжатие)",
                "confidence": round(min(0.95, 0.55 + (entropy - 7.2) * 0.5), 2),
                "reason": f"Shannon entropy is {entropy:.2f} bits/byte (near maximum 8.0).",
                "reason_ru": f"Энтропия Шеннона {entropy:.2f} бит/байт (близко к максимуму 8.0).",
                "suggested_operation": {"op_id": "hex_encode", "params": {"delimiter": "space"}},
            })
        else:
            results.append({
                "kind": "binary",
                "label": "Raw binary data",
                "label_ru": "Сырые бинарные данные",
                "confidence": 0.72,
                "reason": f"Contains non-printable bytes; entropy {entropy:.2f} bits/byte.",
                "reason_ru": f"Содержит непечатаемые байты; энтропия {entropy:.2f} бит/байт.",
                "suggested_operation": {"op_id": "hex_encode", "params": {"delimiter": "space"}},
            })
        return results

    text = payload.as_text(strict=False).strip()
    compact = re.sub(r"\s+", "", text)
    if not text:
        return []

    # 1. Liber Primus / Anglo-Saxon Runes
    rune_cnt = count_runes(text)
    if rune_cnt >= 2:
        ratio = rune_cnt / max(1, len(compact))
        results.append({
            "kind": "liber_primus",
            "label": "Liber Primus / Anglo-Saxon Runes",
            "label_ru": "Liber Primus / Англо-саксонские руны",
            "confidence": round(min(0.99, 0.65 + ratio * 0.34), 2),
            "reason": f"Detected {rune_cnt} Gematria Primus runic characters ({ratio:.0%} of non-space chars).",
            "reason_ru": f"Обнаружено {rune_cnt} рун Gematria Primus ({ratio:.0%} символов).",
            "suggested_operation": {"op_id": "lp_runes_to_latin", "params": {}},
        })

    # 2. Binary (0/1)
    if re.fullmatch(r"[01\s]+", text) and len(compact) >= 8 and len(compact) % 8 == 0:
        results.append({
            "kind": "binary_encoded",
            "label": "Binary (8-bit ASCII)",
            "label_ru": "Двоичный код (8-битный Binary)",
            "confidence": 0.94,
            "reason": f"Only 0/1 characters; length {len(compact)} bits is divisible by 8.",
            "reason_ru": f"Только символы 0/1; длина {len(compact)} бит кратна 8.",
            "suggested_operation": {"op_id": "binary_decode", "params": {}},
        })

    # 3. Morse Code
    if re.fullmatch(r"[.\-_/|\s]+", text) and ("." in text or "-" in text) and re.search(r"[.\-]{2,}", text):
        results.append({
            "kind": "morse",
            "label": "Morse Code",
            "label_ru": "Азбука Морзе",
            "confidence": 0.91,
            "reason": "Input consists strictly of dots, dashes, and separators.",
            "reason_ru": "Ввод состоит только из точек, тире и разделителей.",
            "suggested_operation": {"op_id": "morse_decode", "params": {"language": "EN"}},
        })

    # 4. Hexadecimal
    hex_clean = re.sub(r"(?:0[xX]|\\x|[\s:\-,])+", "", text)
    if (
        len(hex_clean) >= 4
        and len(hex_clean) % 2 == 0
        and re.fullmatch(r"[0-9a-fA-F]+", hex_clean)
        and not re.fullmatch(r"[01]+", hex_clean)
    ):
        conf = 0.88 if re.search(r"(?:0[xX]|\\x|\s|:)", text) or re.search(r"[a-fA-F]", hex_clean) else 0.62
        results.append({
            "kind": "hex",
            "label": "Hexadecimal",
            "label_ru": "Шестнадцатеричная строка (Hex)",
            "confidence": conf,
            "reason": f"Even-length hex digit string ({len(hex_clean)} chars / {len(hex_clean)//2} bytes).",
            "reason_ru": f"Чётная строка шестнадцатеричных символов ({len(hex_clean)//2} байт).",
            "suggested_operation": {"op_id": "hex_decode", "params": {}},
        })

    # 5. Base64
    if len(compact) >= 4 and re.fullmatch(r"[A-Za-z0-9+/=_\-]+", compact):
        # Avoid flagging pure natural English words without padding/digits unless divisible & decodes nicely
        has_b64_markers = bool(re.search(r"[0-9+/=]", compact)) or (len(compact) % 4 == 0 and len(compact) >= 12)
        if has_b64_markers:
            padded = compact + ("=" * ((4 - len(compact) % 4) % 4))
            try:
                dec = base64.urlsafe_b64decode(padded) if ("-" in padded or "_" in padded) else base64.b64decode(padded, validate=True)
                if dec:
                    printable = sum(1 for b in dec if 32 <= b <= 126 or b in (9, 10, 13)) / len(dec)
                    conf = 0.90 if printable > 0.85 else 0.62
                    if compact.endswith("="):
                        conf = min(0.96, conf + 0.06)
                    results.append({
                        "kind": "base64",
                        "label": "Base64",
                        "label_ru": "Base64",
                        "confidence": round(conf, 2),
                        "reason": f"Valid Base64 alphabet ({len(dec)} decoded bytes, {printable:.0%} printable).",
                        "reason_ru": f"Валидный Base64 ({len(dec)} байт, {printable:.0%} печатаемых).",
                        "suggested_operation": {"op_id": "base64_decode", "params": {"url_safe": "-" in padded or "_" in padded}},
                    })
            except Exception:
                pass

    # 6. Base32
    if len(compact) >= 8 and re.fullmatch(r"[A-Z2-7=]+", compact.upper()) and (len(compact) % 8 == 0 or "=" in compact):
        if any(c in "234567=" for c in compact):
            results.append({
                "kind": "base32",
                "label": "Base32",
                "label_ru": "Base32",
                "confidence": 0.82 if "=" in compact else 0.68,
                "reason": "Matches RFC 4648 Base32 character set (A–Z, 2–7, '=').",
                "reason_ru": "Соответствует алфавиту Base32 (A–Z, 2–7, '=').",
                "suggested_operation": {"op_id": "base32_decode", "params": {}},
            })

    # 7. URL Encoding
    pct_hits = len(re.findall(r"%[0-9a-fA-F]{2}", text))
    if pct_hits >= 1:
        results.append({
            "kind": "url_encoded",
            "label": "URL-encoded text",
            "label_ru": "URL-кодированный текст",
            "confidence": round(min(0.94, 0.55 + pct_hits * 0.1), 2),
            "reason": f"Found {pct_hits} percent-encoded byte sequences (%XX).",
            "reason_ru": f"Найдено {pct_hits} процентных последовательностей (%XX).",
            "suggested_operation": {"op_id": "url_decode", "params": {}},
        })

    # 8. HTML Entities
    html_hits = len(re.findall(r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z]{2,8});", text))
    if html_hits >= 1:
        results.append({
            "kind": "html_entities",
            "label": "HTML Entities",
            "label_ru": "HTML-сущности",
            "confidence": round(min(0.94, 0.60 + html_hits * 0.1), 2),
            "reason": f"Found {html_hits} HTML entity escapes (&...;).",
            "reason_ru": f"Найдено {html_hits} HTML-сущностей (&...;).",
            "suggested_operation": {"op_id": "html_entities_decode", "params": {}},
        })

    # 9. Decimal ASCII Codes
    if re.fullmatch(r"\d+(?:[\s,;]+\d+){3,}", text):
        nums = [int(x) for x in re.split(r"[\s,;]+", text)]
        if all(0 <= n <= 255 for n in nums):
            printable_nums = sum(1 for n in nums if 32 <= n <= 126 or n in (9, 10, 13)) / len(nums)
            if printable_nums > 0.7:
                results.append({
                    "kind": "ascii_codes",
                    "label": "Decimal ASCII byte codes",
                    "label_ru": "Десятичные коды ASCII",
                    "confidence": round(min(0.92, 0.60 + printable_nums * 0.3), 2),
                    "reason": f"{len(nums)} integers in 0–255 ({printable_nums:.0%} printable ASCII).",
                    "reason_ru": f"{len(nums)} чисел в диапазоне 0–255 ({printable_nums:.0%} печатаемый ASCII).",
                    "suggested_operation": {"op_id": "ascii_codes_decode", "params": {}},
                })

    # 10. Language / Classical Cipher heuristics (when alphabetic)
    en_cnt = sum(1 for c in text.upper() if "A" <= c <= "Z")
    ru_cnt = sum(1 for c in text.upper() if ("А" <= c <= "Я") or c == "Ё")
    if en_cnt >= 8 and en_cnt >= ru_cnt:
        ic = index_of_coincidence(text, EN)
        chi = chi_squared(text, EN_FREQ)
        avg_chi = chi / max(1, en_cnt)
        if avg_chi < 1.8 and ic > 0.052:
            results.append({
                "kind": "plaintext_en",
                "label": "English plaintext",
                "label_ru": "Английский открытый текст",
                "confidence": round(min(0.92, 0.60 + max(0, 1.8 - avg_chi) * 0.2), 2),
                "reason": f"IC={ic:.4f} (EN≈0.0667), low χ²/char={avg_chi:.2f}.",
                "reason_ru": f"IC={ic:.4f} (EN≈0.0667), низкий χ²/символ={avg_chi:.2f}.",
                "suggested_operation": None,
            })
        elif ic > 0.054:
            results.append({
                "kind": "monoalphabetic_en",
                "label": "Monoalphabetic cipher (Caesar / Atbash / Sub)",
                "label_ru": "Моноалфавитный шифр (Цезарь / Атбаш / Подстановка)",
                "confidence": 0.72,
                "reason": f"English-like IC={ic:.4f} (≈0.0667), but high χ²/char={avg_chi:.2f} indicates shifted/mapped letters.",
                "reason_ru": f"IC={ic:.4f} близок к EN (0.0667), но высокий χ²/символ={avg_chi:.2f} указывает на сдвиг/замену букв.",
                "suggested_operation": {"op_id": "caesar", "params": {"mode": "decrypt", "shift": 3, "alphabet": "EN"}},
            })
        elif 0.036 <= ic <= 0.052 and en_cnt >= 25:
            results.append({
                "kind": "polyalphabetic_en",
                "label": "Polyalphabetic cipher (Vigenère / Beaufort)",
                "label_ru": "Полиалфавитный шифр (Виженер / Бофор)",
                "confidence": 0.70,
                "reason": f"Flattened IC={ic:.4f} (between random 0.0385 and English 0.0667).",
                "reason_ru": f"Сглаженный IC={ic:.4f} (между случайным 0.0385 и английским 0.0667).",
                "suggested_operation": {"op_id": "vigenere", "params": {"mode": "decrypt", "alphabet": "EN"}},
            })

    if ru_cnt >= 8 and ru_cnt > en_cnt:
        ic = index_of_coincidence(text, RU)
        chi = chi_squared(text, RU_FREQ)
        avg_chi = chi / max(1, ru_cnt)
        if avg_chi < 2.2 and ic > 0.044:
            results.append({
                "kind": "plaintext_ru",
                "label": "Russian plaintext",
                "label_ru": "Русский открытый текст",
                "confidence": round(min(0.92, 0.60 + max(0, 2.2 - avg_chi) * 0.18), 2),
                "reason": f"IC={ic:.4f} (RU≈0.0553), low χ²/char={avg_chi:.2f}.",
                "reason_ru": f"IC={ic:.4f} (RU≈0.0553), низкий χ²/символ={avg_chi:.2f}.",
                "suggested_operation": None,
            })
        elif ic > 0.046:
            results.append({
                "kind": "monoalphabetic_ru",
                "label": "Monoalphabetic cipher RU (Caesar / Atbash)",
                "label_ru": "Моноалфавитный шифр RU (Цезарь / Атбаш)",
                "confidence": 0.72,
                "reason": f"Russian-like IC={ic:.4f}, elevated χ²/char={avg_chi:.2f}.",
                "reason_ru": f"IC={ic:.4f} близок к RU (0.0553), высокий χ²/символ={avg_chi:.2f}.",
                "suggested_operation": {"op_id": "caesar", "params": {"mode": "decrypt", "shift": 3, "alphabet": "RU"}},
            })
        elif 0.030 <= ic <= 0.044 and ru_cnt >= 25:
            results.append({
                "kind": "polyalphabetic_ru",
                "label": "Polyalphabetic cipher RU (Vigenère)",
                "label_ru": "Полиалфавитный шифр RU (Виженер)",
                "confidence": 0.68,
                "reason": f"Flattened IC={ic:.4f} (between random 0.0303 and Russian 0.0553).",
                "reason_ru": f"Сглаженный IC={ic:.4f} (между случайным 0.0303 и русским 0.0553).",
                "suggested_operation": {"op_id": "vigenere", "params": {"mode": "decrypt", "alphabet": "RU"}},
            })

    results.sort(key=lambda r: r["confidence"], reverse=True)
    return results
