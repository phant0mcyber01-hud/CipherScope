"""Magic hypothesis search: bounded automated cracking of encodings, ciphers, and runes."""

from __future__ import annotations

import math
import re
import time
from typing import Any

from cipherscope.analysis.freq_tables import (
    EN_COMMON_BIGRAMS,
    EN_COMMON_WORDS,
    EN_FREQ,
    RU_COMMON_BIGRAMS,
    RU_COMMON_WORDS,
    RU_FREQ,
)
from cipherscope.analysis.stats import chi_squared, index_of_coincidence
from cipherscope.ciphers.classic import _single_byte_xor_table, fast_xor_bytes
from cipherscope.core.alphabets import EN, RU
from cipherscope.core.limits import DEFAULT_MAGIC_TIMEOUT_MS, MAX_MAGIC_TIMEOUT_MS
from cipherscope.core.registry import registry
from cipherscope.core.types import DataPayload, OperationError
from cipherscope.modules.liber_primus.gematria import count_runes

_NONPRINTABLE_ASCII = bytes(
    b for b in range(256) if not (32 <= b <= 126 or b in (9, 10, 13))
)


def _score_english(text: str) -> float:
    if not text:
        return -1000.0
    total = len(text)
    printable = sum(1 for c in text if 32 <= ord(c) <= 126 or c in "\n\r\t")
    print_ratio = printable / total
    if print_ratio < 0.7:
        return -500.0 + print_ratio * 200.0

    up = text.upper()
    letters = [c for c in up if "A" <= c <= "Z"]
    if not letters:
        return -200.0

    letter_ratio = len(letters) / total
    # Letter frequency correlation (dot product with normalized EN frequencies)
    freq_sum = sum(EN_FREQ[c] for c in letters) / len(letters)
    # Word hits
    words = [w for w in re.split(r"[^A-Z]+", up) if w]
    word_hits = sum(1 for w in words if w in EN_COMMON_WORDS)
    word_bonus = (word_hits / max(1, len(words))) * 22.0 if words else 0.0
    # Bigram hits
    bg_hits = 0
    bg_total = max(1, len(letters) - 1)
    for i in range(len(letters) - 1):
        if letters[i] + letters[i + 1] in EN_COMMON_BIGRAMS:
            bg_hits += 1
    bg_bonus = (bg_hits / bg_total) * 14.0

    chi = chi_squared("".join(letters), EN_FREQ)
    chi_penalty = min(30.0, (chi / max(1, len(letters))) * 1.4)

    # Space frequency near 12-22% is a strong English signal on multi-word text
    space_ratio = text.count(" ") / total
    space_bonus = 4.0 if (0.08 <= space_ratio <= 0.25 and total >= 8) else 0.0
    bad_chars = sum(1 for c in text if c in "`~^|\\{}[]<>")
    bad_penalty = bad_chars * 1.2

    return round(
        freq_sum * 2.2
        + word_bonus
        + bg_bonus
        + space_bonus
        + letter_ratio * 8.0
        + print_ratio * 6.0
        - chi_penalty
        - bad_penalty,
        3,
    )


def _score_russian(text: str) -> float:
    if not text:
        return -1000.0
    total = len(text)
    up = text.upper()
    letters = [c for c in up if ("А" <= c <= "Я") or c == "Ё"]
    if not letters:
        return -200.0

    letter_ratio = len(letters) / total
    freq_sum = sum(RU_FREQ.get(c, 0.0) for c in letters) / len(letters)
    words = [w for w in re.split(r"[^А-ЯЁ]+", up) if w]
    word_hits = sum(1 for w in words if w in RU_COMMON_WORDS)
    word_bonus = (word_hits / max(1, len(words))) * 24.0 if words else 0.0

    bg_hits = 0
    bg_total = max(1, len(letters) - 1)
    for i in range(len(letters) - 1):
        if letters[i] + letters[i + 1] in RU_COMMON_BIGRAMS:
            bg_hits += 1
    bg_bonus = (bg_hits / bg_total) * 14.0

    chi = chi_squared("".join(letters), RU_FREQ)
    chi_penalty = min(30.0, (chi / max(1, len(letters))) * 1.4)
    space_ratio = text.count(" ") / total
    space_bonus = 4.0 if (0.08 <= space_ratio <= 0.25 and total >= 8) else 0.0

    return round(
        freq_sum * 2.3 + word_bonus + bg_bonus + space_bonus + letter_ratio * 8.0 - chi_penalty,
        3,
    )


def _score_text(text: str, language: str = "auto") -> tuple[float, str]:
    lang = language.upper()
    if lang == "EN":
        return _score_english(text), "EN"
    if lang == "RU":
        return _score_russian(text), "RU"
    s_en = _score_english(text)
    s_ru = _score_russian(text)
    if s_ru > s_en:
        return s_ru, "RU"
    return s_en, "EN"


def _run_op(op_id: str, payload: DataPayload, params: dict[str, Any]) -> DataPayload | None:
    try:
        spec = registry.get(op_id)
        resolved = spec.resolve_params(params)
        return spec.fn(payload, resolved).payload
    except (OperationError, Exception):
        return None


def _guess_vigenere_key(text: str, alpha: str, freq_table: dict[str, float], key_len: int) -> str:
    upper = alpha.upper()
    m = len(upper)
    idx_map = {c: i for i, c in enumerate(upper)}
    expected_vec = [freq_table[c] * 0.01 for c in upper]
    letter_idxs = [idx_map[c] for c in text.upper() if c in idx_map]

    key_shifts: list[int] = []
    for pos in range(key_len):
        col = letter_idxs[pos::key_len]
        col_n = len(col)
        if col_n == 0:
            key_shifts.append(0)
            continue
        hist = [0] * m
        for idx in col:
            hist[idx] += 1
        best_shift = 0
        best_chi = float("inf")
        for shift in range(m):
            val = 0.0
            for plain_i in range(m):
                exp = col_n * expected_vec[plain_i]
                if exp > 0.0:
                    obs = hist[(plain_i + shift) % m]
                    diff = obs - exp
                    val += (diff * diff) / exp
            if val < best_chi:
                best_chi = val
                best_shift = shift
        key_shifts.append(best_shift)

    # Fast coordinate-descent refinement on full text readability score
    scorer = _score_russian if alpha == RU else _score_english
    sample_text = text[:2048]
    sample_tokens: list[int] = [idx_map.get(ch.upper(), -1) for ch in sample_text]

    def _decrypt_with(shifts: list[int]) -> str:
        out: list[str] = []
        append = out.append
        ki = 0
        for raw_ch, tok in zip(sample_text, sample_tokens):
            if tok >= 0:
                append(upper[(tok - shifts[ki % key_len]) % m])
                ki += 1
            else:
                append(raw_ch)
        return "".join(out)

    cur_score = scorer(_decrypt_with(key_shifts))
    for _ in range(2):
        improved = False
        for pos in range(key_len):
            orig = key_shifts[pos]
            best_s = orig
            for shift in range(m):
                if shift == orig:
                    continue
                key_shifts[pos] = shift
                sc = scorer(_decrypt_with(key_shifts))
                if sc > cur_score + 0.01:
                    cur_score = sc
                    best_s = shift
                    improved = True
            key_shifts[pos] = best_s
        if not improved:
            break

    return "".join(upper[s] for s in key_shifts)


def _hamming_bytes(a: bytes, b: bytes) -> int:
    return sum((x ^ y).bit_count() for x, y in zip(a, b))


def _guess_xor_key_repeating(data: bytes, max_klen: int = 8) -> bytes | None:
    if len(data) < 16:
        return None
    upper_k = min(max_klen, len(data) // 4)
    if upper_k < 2:
        return None

    klen_scores: list[tuple[float, int]] = []
    for k in range(2, upper_k + 1):
        blocks = [data[i : i + k] for i in range(0, min(len(data), k * 6), k) if len(data[i : i + k]) == k]
        if len(blocks) < 2:
            continue
        total_d = 0
        pairs = 0
        for i in range(len(blocks) - 1):
            total_d += _hamming_bytes(blocks[i], blocks[i + 1])
            pairs += 1
        norm = (total_d / pairs) / k
        klen_scores.append((norm, k))
    klen_scores.sort()

    best_key: bytes | None = None
    best_score = -1000.0
    for _, k in klen_scores[:3]:
        key = bytearray()
        for pos in range(k):
            col = data[pos::k]
            best_b = 0
            best_col_score = -1000.0
            for kb in range(256):
                dec = col if kb == 0 else col.translate(_single_byte_xor_table(kb))
                if dec.translate(None, _NONPRINTABLE_ASCII) != dec:
                    continue
                txt = dec.decode("ascii", errors="ignore")
                sc = sum(EN_FREQ.get(c.upper(), 0.0) for c in txt) + txt.count(" ") * 14.0
                if sc > best_col_score:
                    best_col_score = sc
                    best_b = kb
            key.append(best_b)
        dec_full = fast_xor_bytes(data, bytes(key))
        try:
            txt = dec_full.decode("utf-8")
        except UnicodeDecodeError:
            continue
        sc = _score_english(txt)
        if sc > best_score:
            best_score = sc
            best_key = bytes(key)
    return best_key


def run_magic(
    payload: DataPayload,
    max_results: int = 12,
    timeout_ms: int = DEFAULT_MAGIC_TIMEOUT_MS,
    depth: int = 2,
    language: str = "auto",
) -> dict[str, Any]:
    start = time.perf_counter()
    limit_ms = max(200, min(int(timeout_ms), MAX_MAGIC_TIMEOUT_MS))
    deadline = start + (limit_ms / 1000.0)

    candidates: list[dict[str, Any]] = []
    seen_outputs: set[str] = set()
    timed_out = False

    def expired() -> bool:
        nonlocal timed_out
        if time.perf_counter() >= deadline:
            timed_out = True
            return True
        return False

    def record(
        recipe: list[dict[str, Any]],
        out_payload: DataPayload,
        description: str,
        description_ru: str,
        override_score: float | None = None,
        override_lang: str | None = None,
    ) -> None:
        if out_payload.raw == payload.raw:
            return
        if out_payload.is_binary():
            return
        txt = out_payload.as_text(strict=False)
        if not txt.strip() or "\ufffd" in txt:
            return
        norm_key = txt[:300]
        if norm_key in seen_outputs:
            return
        seen_outputs.add(norm_key)
        score, lang = (override_score, override_lang or "EN") if override_score is not None else _score_text(txt, language)
        candidates.append(
            {
                "score": round(score, 2),
                "language": lang,
                "description": description,
                "description_ru": description_ru,
                "output_preview": txt[:600],
                "recipe": recipe,
            }
        )

    def explore_level(current: DataPayload, prefix_recipe: list[dict[str, Any]], cur_depth: int) -> None:
        if expired() or cur_depth > depth:
            return
        text = current.as_text(strict=False).strip()
        compact = re.sub(r"\s+", "", text)
        if not text:
            return

        # 1. Direct encodings (allow depth recursion on valid decodes)
        decoded_branches: list[tuple[DataPayload, list[dict[str, Any]], str, str]] = []

        if re.fullmatch(r"[01\s]+", text) and len(compact) >= 8 and len(compact) % 8 == 0:
            res = _run_op("binary_decode", current, {})
            if res and res.raw:
                step = {"op_id": "binary_decode", "params": {}}
                decoded_branches.append((res, prefix_recipe + [step], "Binary decoded", "Декодировано из Binary"))

        if re.fullmatch(r"[.\-_/|\s]+", text) and re.search(r"[.\-]{2,}", text):
            for lang_code in ("EN", "RU"):
                res = _run_op("morse_decode", current, {"language": lang_code})
                if res and res.raw and "?" not in res.as_text():
                    step = {"op_id": "morse_decode", "params": {"language": lang_code}}
                    decoded_branches.append((res, prefix_recipe + [step], f"Morse decoded ({lang_code})", f"Азбука Морзе ({lang_code})"))

        hex_clean = re.sub(r"(?:0[xX]|\\x|[\s:\-,])+", "", text)
        if len(hex_clean) >= 4 and len(hex_clean) % 2 == 0 and re.fullmatch(r"[0-9a-fA-F]+", hex_clean) and not re.fullmatch(r"[01]+", hex_clean):
            res = _run_op("hex_decode", current, {})
            if res and res.raw:
                step = {"op_id": "hex_decode", "params": {}}
                decoded_branches.append((res, prefix_recipe + [step], "Hex decoded", "Декодировано из Hex"))

        if len(compact) >= 4 and re.fullmatch(r"[A-Za-z0-9+/=_\-]+", compact):
            url_safe = "-" in compact or "_" in compact
            res = _run_op("base64_decode", current, {"url_safe": url_safe, "lenient": True})
            if res and res.raw:
                printable = sum(1 for b in res.raw if 32 <= b <= 126 or b in (9, 10, 13)) / len(res.raw)
                # Also allow binary result if it might be XORed text at depth+1
                if printable >= 0.7 or (cur_depth < depth and len(res.raw) >= 4):
                    step = {"op_id": "base64_decode", "params": {"url_safe": url_safe, "lenient": True}}
                    decoded_branches.append((res, prefix_recipe + [step], "Base64 decoded", "Декодировано из Base64"))

        if len(compact) >= 8 and re.fullmatch(r"[A-Z2-7=]+", compact.upper()) and any(c in "234567=" for c in compact):
            res = _run_op("base32_decode", current, {"lenient": True})
            if res and res.raw:
                step = {"op_id": "base32_decode", "params": {"lenient": True}}
                decoded_branches.append((res, prefix_recipe + [step], "Base32 decoded", "Декодировано из Base32"))

        if re.search(r"%[0-9a-fA-F]{2}", text):
            res = _run_op("url_decode", current, {})
            if res and res.raw != current.raw:
                step = {"op_id": "url_decode", "params": {}}
                decoded_branches.append((res, prefix_recipe + [step], "URL decoded", "URL декодирование"))

        if re.search(r"&(?:#\d+|#x[0-9a-fA-F]+|[a-zA-Z]{2,8});", text):
            res = _run_op("html_entities_decode", current, {})
            if res and res.raw != current.raw:
                step = {"op_id": "html_entities_decode", "params": {}}
                decoded_branches.append((res, prefix_recipe + [step], "HTML entities decoded", "HTML-сущности декодированы"))

        for dec_payload, dec_recipe, d_en, d_ru in decoded_branches:
            if expired():
                return
            record(dec_recipe, dec_payload, d_en, d_ru)
            if cur_depth < depth:
                explore_level(dec_payload, dec_recipe, cur_depth + 1)

        # 2. Liber Primus Runes
        if count_runes(text) >= 2:
            # Direct transliteration
            r_lat = _run_op("lp_runes_to_latin", current, {})
            if r_lat:
                record(
                    prefix_recipe + [{"op_id": "lp_runes_to_latin", "params": {}}],
                    r_lat,
                    "Liber Primus: Runes → Latin",
                    "Liber Primus: Руны → Латиница",
                )
            # Atbash + Latin
            r_at = _run_op("lp_rune_atbash", current, {})
            if r_at:
                r_at_lat = _run_op("lp_runes_to_latin", r_at, {})
                if r_at_lat:
                    record(
                        prefix_recipe + [
                            {"op_id": "lp_rune_atbash", "params": {}},
                            {"op_id": "lp_runes_to_latin", "params": {}},
                        ],
                        r_at_lat,
                        "Liber Primus: Rune Atbash → Latin",
                        "Liber Primus: Атбаш рун → Латиница",
                    )
            # Rune shifts 1..28
            for shift in range(1, 29):
                if expired():
                    return
                r_sh = _run_op("lp_rune_shift", current, {"mode": "decrypt", "shift": shift})
                if r_sh:
                    r_sh_lat = _run_op("lp_runes_to_latin", r_sh, {})
                    if r_sh_lat:
                        record(
                            prefix_recipe + [
                                {"op_id": "lp_rune_shift", "params": {"mode": "decrypt", "shift": shift}},
                                {"op_id": "lp_runes_to_latin", "params": {}},
                            ],
                            r_sh_lat,
                            f"Liber Primus: Rune Shift (−{shift}) → Latin",
                            f"Liber Primus: Сдвиг рун (−{shift}) → Латиница",
                        )
            # Prime / Totient shift decrypt
            for formula in ("totient", "prime"):
                r_pt = _run_op("lp_prime_totient_shift", current, {"mode": "decrypt", "formula": formula, "prime_offset": 0})
                if r_pt:
                    r_pt_lat = _run_op("lp_runes_to_latin", r_pt, {})
                    if r_pt_lat:
                        record(
                            prefix_recipe + [
                                {"op_id": "lp_prime_totient_shift", "params": {"mode": "decrypt", "formula": formula, "prime_offset": 0}},
                                {"op_id": "lp_runes_to_latin", "params": {}},
                            ],
                            r_pt_lat,
                            f"Liber Primus: {formula} shift → Latin",
                            f"Liber Primus: сдвиг {formula} → Латиница",
                        )

        # 3. Caesar / ROT13 / ROT47 / Atbash
        en_cnt = sum(1 for c in text.upper() if "A" <= c <= "Z")
        ru_cnt = sum(1 for c in text.upper() if ("А" <= c <= "Я") or c == "Ё")

        if en_cnt >= 3:
            for shift in range(1, 26):
                if expired():
                    return
                res = _run_op("caesar", current, {"mode": "decrypt", "shift": shift, "alphabet": "EN"})
                if res:
                    label = "ROT13" if shift == 13 else f"Caesar EN (shift −{shift})"
                    label_ru = "ROT13" if shift == 13 else f"Цезарь EN (сдвиг −{shift})"
                    step = {"op_id": "rot13", "params": {}} if shift == 13 else {"op_id": "caesar", "params": {"mode": "decrypt", "shift": shift, "alphabet": "EN"}}
                    record(prefix_recipe + [step], res, label, label_ru)

            res_at = _run_op("atbash", current, {"alphabet": "EN"})
            if res_at:
                record(prefix_recipe + [{"op_id": "atbash", "params": {"alphabet": "EN"}}], res_at, "Atbash (EN)", "Атбаш (EN)")

        if ru_cnt >= 3:
            for shift in range(1, 33):
                if expired():
                    return
                res = _run_op("caesar", current, {"mode": "decrypt", "shift": shift, "alphabet": "RU"})
                if res:
                    record(
                        prefix_recipe + [{"op_id": "caesar", "params": {"mode": "decrypt", "shift": shift, "alphabet": "RU"}}],
                        res,
                        f"Caesar RU (shift −{shift})",
                        f"Цезарь RU (сдвиг −{shift})",
                    )
            res_at_ru = _run_op("atbash", current, {"alphabet": "RU"})
            if res_at_ru:
                record(prefix_recipe + [{"op_id": "atbash", "params": {"alphabet": "RU"}}], res_at_ru, "Atbash (RU)", "Атбаш (RU)")

        if any(33 <= ord(c) <= 126 for c in text) and len(text) >= 4:
            res_r47 = _run_op("rot47", current, {})
            if res_r47:
                record(prefix_recipe + [{"op_id": "rot47", "params": {}}], res_r47, "ROT47", "ROT47")

        # 4. Affine (EN, check only when enough letters)
        if en_cnt >= 10:
            coprimes = [a for a in range(3, 26, 2) if math.gcd(a, 26) == 1]
            for a in coprimes:
                if expired():
                    return
                for b in range(26):
                    res = _run_op("affine", current, {"mode": "decrypt", "a": a, "b": b, "alphabet": "EN"})
                    if res:
                        txt_out = res.as_text()
                        sc = _score_english(txt_out)
                        if sc > 14.0:
                            record(
                                prefix_recipe + [{"op_id": "affine", "params": {"mode": "decrypt", "a": a, "b": b, "alphabet": "EN"}}],
                                res,
                                f"Affine EN (a={a}, b={b})",
                                f"Аффинный шифр EN (a={a}, b={b})",
                                override_score=sc,
                                override_lang="EN",
                            )

        # 5. Rail Fence (rails 2..8)
        if len(text) >= 6:
            for rails in range(2, min(9, len(text))):
                if expired():
                    return
                res = _run_op("rail_fence", current, {"mode": "decrypt", "rails": rails, "offset": 0})
                if res:
                    record(
                        prefix_recipe + [{"op_id": "rail_fence", "params": {"mode": "decrypt", "rails": rails, "offset": 0}}],
                        res,
                        f"Rail Fence ({rails} rails)",
                        f"Изгородь ({rails} рельсы)",
                    )

        # 6. Single-byte XOR (1..255) using C-level bytes.translate
        raw_cur = current.raw
        if 4 <= len(raw_cur) <= 8192:
            max_bad = int(len(raw_cur) * 0.15)
            for kb in range(1, 256):
                if kb % 32 == 0 and expired():
                    return
                dec = raw_cur.translate(_single_byte_xor_table(kb))
                # Fast C-level printable ratio rejection via translate deletion
                if len(dec.translate(None, _NONPRINTABLE_ASCII)) < len(dec) - max_bad:
                    continue
                try:
                    txt_x = dec.decode("utf-8")
                except UnicodeDecodeError:
                    continue
                sc, lang_x = _score_text(txt_x, language)
                if sc > 12.0:
                    key_hex = f"{kb:02x}"
                    record(
                        prefix_recipe + [{"op_id": "xor", "params": {"key": key_hex, "key_format": "hex", "input_format": "raw", "output_format": "raw"}}],
                        DataPayload.from_bytes(dec),
                        f"Single-byte XOR (key 0x{key_hex})",
                        f"Однобайтовый XOR (ключ 0x{key_hex})",
                        override_score=sc,
                        override_lang=lang_x,
                    )

            # Repeating-key XOR
            if len(raw_cur) >= 16 and not expired():
                rkey = _guess_xor_key_repeating(raw_cur, max_klen=8)
                if rkey:
                    dec_r = fast_xor_bytes(raw_cur, rkey)
                    key_hex = rkey.hex()
                    record(
                        prefix_recipe + [{"op_id": "xor", "params": {"key": key_hex, "key_format": "hex", "input_format": "raw", "output_format": "raw"}}],
                        DataPayload.from_bytes(dec_r),
                        f"Repeating-key XOR (key 0x{key_hex})",
                        f"Повторяющийся XOR (ключ 0x{key_hex})",
                    )

        # 7. Vigenere auto-crack via IC-ranked key lengths
        if en_cnt >= 28 and not expired():
            letters = "".join(c for c in text.upper() if "A" <= c <= "Z")
            ic_ranks = []
            for k in range(2, min(13, len(letters) // 3) + 1):
                avg_ic = sum(index_of_coincidence(letters[i::k], EN) for i in range(k)) / k
                ic_ranks.append((abs(avg_ic - 0.0667), k))
            ic_ranks.sort()
            for _, k in ic_ranks[:3]:
                if expired():
                    return
                guessed = _guess_vigenere_key(text, EN, EN_FREQ, k)
                res_v = _run_op("vigenere", current, {"mode": "decrypt", "key": guessed, "alphabet": "EN"})
                if res_v:
                    record(
                        prefix_recipe + [{"op_id": "vigenere", "params": {"mode": "decrypt", "key": guessed, "alphabet": "EN"}}],
                        res_v,
                        f"Vigenère EN (key '{guessed}')",
                        f"Виженер EN (ключ '{guessed}')",
                    )

        if ru_cnt >= 28 and not expired():
            letters = "".join(c for c in text.upper() if ("А" <= c <= "Я") or c == "Ё")
            ic_ranks = []
            for k in range(2, min(13, len(letters) // 3) + 1):
                avg_ic = sum(index_of_coincidence(letters[i::k], RU) for i in range(k)) / k
                ic_ranks.append((abs(avg_ic - 0.0553), k))
            ic_ranks.sort()
            for _, k in ic_ranks[:3]:
                if expired():
                    return
                guessed = _guess_vigenere_key(text, RU, RU_FREQ, k)
                res_v = _run_op("vigenere", current, {"mode": "decrypt", "key": guessed, "alphabet": "RU"})
                if res_v:
                    record(
                        prefix_recipe + [{"op_id": "vigenere", "params": {"mode": "decrypt", "key": guessed, "alphabet": "RU"}}],
                        res_v,
                        f"Vigenère RU (key '{guessed}')",
                        f"Виженер RU (ключ '{guessed}')",
                    )

    explore_level(payload, [], 1)

    candidates.sort(key=lambda c: c["score"], reverse=True)
    top = candidates[:max_results]
    if top:
        hi = max(top[0]["score"], 1.0)
        lo = min(top[-1]["score"], 0.0)
        span = max(1.0, hi - lo)
        for item in top:
            item["confidence"] = round(max(0.05, min(0.99, (item["score"] - lo) / span * 0.9 + 0.09)), 2)

    elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return {
        "results": top,
        "elapsed_ms": elapsed_ms,
        "timed_out": timed_out,
        "total_candidates": len(candidates),
    }
