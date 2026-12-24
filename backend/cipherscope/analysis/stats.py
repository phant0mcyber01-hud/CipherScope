"""Statistical cryptanalysis metrics optimized with C-backed byte counting and pre-filtered n-grams."""

from __future__ import annotations

from collections import Counter
import math
from typing import Any

from cipherscope.analysis.freq_tables import EN_FREQ, RU_FREQ
from cipherscope.core.alphabets import EN, RU
from cipherscope.core.types import DataPayload


def shannon_entropy_bytes(data: bytes) -> float:
    """Compute byte-level Shannon entropy using 256 C-level bytes.count scans (zero int boxing)."""
    n = len(data)
    if n == 0:
        return 0.0
    log2 = math.log2
    total = 0.0
    count_fn = data.count
    for b in range(256):
        c = count_fn(b)
        if c:
            p = c / n
            total -= p * log2(p)
    return total


def shannon_entropy_chars(text: str) -> float:
    n = len(text)
    if n == 0:
        return 0.0
    log2 = math.log2
    counts = Counter(text)
    return -sum((c / n) * log2(c / n) for c in counts.values())


def index_of_coincidence(text: str, alphabet: str) -> float:
    counts = Counter(text.upper())
    total = 0
    num = 0
    for ch in alphabet:
        c = counts.get(ch, 0)
        if c:
            total += c
            num += c * (c - 1)
    if total < 2:
        return 0.0
    return num / (total * (total - 1))


def chi_squared(text: str, freq_table: dict[str, float]) -> float:
    counts = Counter(text.upper())
    n = sum(counts.get(ch, 0) for ch in freq_table)
    if n == 0:
        return float("inf")
    score = 0.0
    for ch, expected_pct in freq_table.items():
        expected = n * (expected_pct * 0.01)
        if expected > 0:
            diff = counts.get(ch, 0) - expected
            score += (diff * diff) / expected
    return score


def top_ngrams(text: str, n: int, limit: int = 15, alpha_only: bool = True) -> list[dict[str, Any]]:
    src = text[:65536].upper()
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
    # Cap Kasiski window to 16k letters to guarantee bounded latency on large files
    letters = "".join(ch for ch in text[:32768].upper() if ch.isalpha())[:16384]
    if len(letters) < 12:
        return {"repeats": [], "factor_counts": [], "key_length_candidates": []}

    positions: dict[str, list[int]] = {}
    L = len(letters)
    for n in range(min_len, max_len + 1):
        if L < n:
            continue
        gram_counts = Counter(letters[i : i + n] for i in range(L - n + 1))
        repeated_grams = {g for g, cnt in gram_counts.items() if cnt >= 2}
        if not repeated_grams:
            continue
        for i in range(L - n + 1):
            seq = letters[i : i + n]
            if seq in repeated_grams:
                positions.setdefault(seq, []).append(i)

    repeats: list[dict[str, Any]] = []
    distances: list[int] = []
    for seq, idxs in positions.items():
        dists = [idxs[k + 1] - idxs[k] for k in range(len(idxs) - 1)]
        distances.extend(dists)
        repeats.append({"sequence": seq, "count": len(idxs), "distances": dists[:6]})

    repeats.sort(key=lambda r: (r["count"], len(r["sequence"])), reverse=True)

    factor_counter: Counter[int] = Counter()
    for d in distances:
        for k in range(2, min(max_key, d) + 1):
            if d % k == 0:
                factor_counter[k] += 1

    upper_k = min(max_key, max(1, L // 3))
    ru_hits = sum(1 for c in letters[:512] if ("А" <= c <= "Я") or c == "Ё")
    lang_alpha = RU if ru_hits > min(L, 512) // 2 else EN
    expected_ic = 0.0553 if lang_alpha == RU else 0.0667

    ic_by_period: list[dict[str, Any]] = []
    for k in range(1, upper_k + 1):
        avg_ic = sum(index_of_coincidence(letters[i::k], lang_alpha) for i in range(k)) / k
        ic_by_period.append({"length": k, "avg_ic": round(avg_ic, 4)})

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
    up = text.upper()
    counts_all_upper = Counter(up)
    en_count = sum(counts_all_upper.get(c, 0) for c in EN)
    ru_count = sum(counts_all_upper.get(c, 0) for c in RU)

    if language.upper() in ("EN", "RU"):
        chosen_lang = language.upper()
    else:
        chosen_lang = "RU" if ru_count > en_count else "EN"

    freq_table = RU_FREQ if chosen_lang == "RU" else EN_FREQ
    alpha = RU if chosen_lang == "RU" else EN
    total_letters = ru_count if chosen_lang == "RU" else en_count

    freq_profile = []
    for ch in alpha:
        obs_count = counts_all_upper.get(ch, 0)
        obs_pct = (obs_count / total_letters * 100.0) if total_letters else 0.0
        freq_profile.append(
            {
                "char": ch,
                "count": obs_count,
                "observed_pct": round(obs_pct, 2),
                "expected_pct": round(freq_table[ch], 2),
            }
        )

    all_counts = Counter(text)
    total_chars = len(text)
    top_chars = (
        [
            {
                "char": repr(c)[1:-1] if c in "\n\r\t " else c,
                "count": cnt,
                "pct": round(cnt / total_chars * 100.0, 2),
            }
            for c, cnt in all_counts.most_common(20)
        ]
        if total_chars
        else []
    )

    ic_en = index_of_coincidence(up, EN)
    ic_ru = index_of_coincidence(up, RU)
    chi_en = chi_squared(up, EN_FREQ) if en_count else None
    chi_ru = chi_squared(up, RU_FREQ) if ru_count else None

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
        "bigrams": top_ngrams(up, 2, 15),
        "trigrams": top_ngrams(up, 3, 15),
        "kasiski": kasiski_examination(up),
    }
