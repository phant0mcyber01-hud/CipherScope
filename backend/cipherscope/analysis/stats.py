"""Statistical cryptanalysis metrics: entropy, IC, chi-squared, n-grams, Kasiski."""

from __future__ import annotations

import math
from collections import Counter
from typing import Any

from cipherscope.analysis.freq_tables import EN_FREQ, RU_FREQ
from cipherscope.core.alphabets import EN, RU
from cipherscope.core.types import DataPayload


def shannon_entropy_bytes(data: bytes) -> float:
    if not data:
        return 0.0
    counts = Counter(data)
    n = len(data)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def shannon_entropy_chars(text: str) -> float:
    if not text:
        return 0.0
    counts = Counter(text)
    n = len(text)
    return -sum((c / n) * math.log2(c / n) for c in counts.values())


def index_of_coincidence(text: str, alphabet: str) -> float:
    alpha_set = set(alphabet)
    filtered = [ch for ch in text.upper() if ch in alpha_set]
    n = len(filtered)
    if n < 2:
        return 0.0
    counts = Counter(filtered)
    return sum(c * (c - 1) for c in counts.values()) / (n * (n - 1))


def chi_squared(text: str, freq_table: dict[str, float]) -> float:
    alpha_set = set(freq_table.keys())
    filtered = [ch for ch in text.upper() if ch in alpha_set]
    n = len(filtered)
    if n == 0:
        return float("inf")
    counts = Counter(filtered)
    score = 0.0
    for ch, expected_pct in freq_table.items():
        expected = n * (expected_pct / 100.0)
        if expected > 0:
            diff = counts.get(ch, 0) - expected
            score += (diff * diff) / expected
    return score


def top_ngrams(text: str, n: int, limit: int = 15, alpha_only: bool = True) -> list[dict[str, Any]]:
    src = text.upper()
    if alpha_only:
        src = "".join(ch for ch in src if ch.isalpha())
    if len(src) < n:
        return []
    counts = Counter(src[i : i + n] for i in range(len(src) - n + 1))
    total = sum(counts.values())
    return [
        {"gram": g, "count": c, "pct": round((c / total) * 100.0, 2)}
        for g, c in counts.most_common(limit)
    ]


def kasiski_examination(text: str, min_len: int = 3, max_len: int = 5, max_key: int = 20) -> dict[str, Any]:
    letters = "".join(ch for ch in text.upper() if ch.isalpha())
    if len(letters) < 12:
        return {"repeats": [], "factor_counts": [], "key_length_candidates": []}

    positions: dict[str, list[int]] = {}
    for n in range(min_len, max_len + 1):
        for i in range(len(letters) - n + 1):
            seq = letters[i : i + n]
            positions.setdefault(seq, []).append(i)

    repeats: list[dict[str, Any]] = []
    distances: list[int] = []
    for seq, idxs in positions.items():
        if len(idxs) >= 2:
            dists = [idxs[k + 1] - idxs[k] for k in range(len(idxs) - 1)]
            distances.extend(dists)
            if len(repeats) < 20:
                repeats.append({"sequence": seq, "count": len(idxs), "distances": dists[:6]})

    repeats.sort(key=lambda r: (r["count"], len(r["sequence"])), reverse=True)

    factor_counter: Counter[int] = Counter()
    for d in distances:
        for k in range(2, min(max_key, d) + 1):
            if d % k == 0:
                factor_counter[k] += 1

    # Also compute average IC per period 1..max_key (up to len/3)
    upper_k = min(max_key, max(1, len(letters) // 3))
    lang_alpha = RU if sum(1 for c in letters if "А" <= c <= "Я" or c == "Ё") > len(letters) / 2 else EN
    expected_ic = 0.0553 if lang_alpha == RU else 0.0667

    ic_by_period: list[dict[str, Any]] = []
    for k in range(1, upper_k + 1):
        slices = [letters[i::k] for i in range(k)]
        avg_ic = sum(index_of_coincidence(s, lang_alpha) for s in slices) / k
        ic_by_period.append({"length": k, "avg_ic": round(avg_ic, 4)})

    # Combine Kasiski factor score + IC proximity into ranked key-length candidates
    max_fact = max(factor_counter.values(), default=1)
    combined: list[dict[str, Any]] = []
    for row in ic_by_period:
        k = row["length"]
        if k == 1:
            continue
        f_score = (factor_counter.get(k, 0) / max_fact) if factor_counter else 0.0
        ic_diff = abs(row["avg_ic"] - expected_ic)
        ic_score = max(0.0, 1.0 - (ic_diff / 0.04))
        total_score = round(ic_score * 0.65 + f_score * 0.35, 3)
        combined.append(
            {
                "length": k,
                "avg_ic": row["avg_ic"],
                "kasiski_hits": factor_counter.get(k, 0),
                "score": total_score,
            }
        )
    combined.sort(key=lambda r: r["score"], reverse=True)

    return {
        "repeats": repeats[:15],
        "factor_counts": [{"factor": f, "count": c} for f, c in factor_counter.most_common(12)],
        "ic_by_period": ic_by_period,
        "key_length_candidates": combined[:6],
    }


def analyze_text(payload: DataPayload, language: str = "auto") -> dict[str, Any]:
    text = payload.as_text(strict=False)
    en_count = sum(1 for c in text.upper() if "A" <= c <= "Z")
    ru_count = sum(1 for c in text.upper() if ("А" <= c <= "Я") or c == "Ё")

    if language.upper() in ("EN", "RU"):
        chosen_lang = language.upper()
    else:
        chosen_lang = "RU" if ru_count > en_count else "EN"

    freq_table = RU_FREQ if chosen_lang == "RU" else EN_FREQ
    alpha = RU if chosen_lang == "RU" else EN
    alpha_set = set(alpha)
    letters = [c for c in text.upper() if c in alpha_set]
    counts = Counter(letters)
    total_letters = len(letters)

    freq_profile = []
    for ch in alpha:
        obs_count = counts.get(ch, 0)
        obs_pct = (obs_count / total_letters * 100.0) if total_letters else 0.0
        freq_profile.append(
            {
                "char": ch,
                "count": obs_count,
                "observed_pct": round(obs_pct, 2),
                "expected_pct": round(freq_table[ch], 2),
            }
        )

    # All unique char counts (useful for non-alpha/punctuation/symbols)
    all_counts = Counter(text)
    total_chars = len(text)
    top_chars = [
        {"char": repr(c)[1:-1] if c in "\n\r\t " else c, "count": cnt, "pct": round(cnt / total_chars * 100.0, 2)}
        for c, cnt in all_counts.most_common(20)
    ] if total_chars else []

    ic_en = index_of_coincidence(text, EN)
    ic_ru = index_of_coincidence(text, RU)
    chi_en = chi_squared(text, EN_FREQ) if en_count else None
    chi_ru = chi_squared(text, RU_FREQ) if ru_count else None

    return {
        "language": chosen_lang,
        "byte_length": len(payload.raw),
        "char_length": total_chars,
        "en_letters": en_count,
        "ru_letters": ru_count,
        "entropy_bytes": round(shannon_entropy_bytes(payload.raw), 4),
        "entropy_chars": round(shannon_entropy_chars(text), 4),
        "ic_en": round(ic_en, 5),
        "ic_ru": round(ic_ru, 5),
        "chi_sq_en": round(chi_en, 2) if chi_en is not None and math.isfinite(chi_en) else None,
        "chi_sq_ru": round(chi_ru, 2) if chi_ru is not None and math.isfinite(chi_ru) else None,
        "expected_ic": 0.0553 if chosen_lang == "RU" else 0.0667,
        "freq_profile": freq_profile,
        "top_chars": top_chars,
        "bigrams": top_ngrams(text, 2, 15),
        "trigrams": top_ngrams(text, 3, 15),
        "kasiski": kasiski_examination(text),
    }
