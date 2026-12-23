"""Canonical Gematria Primus table, prime helpers, and custom table loader."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Iterable

from cipherscope.core.types import OperationError


@dataclass(frozen=True, slots=True)
class RuneEntry:
    index: int
    rune: str
    latin: str
    aliases: tuple[str, ...]
    prime: int


# Canonical 29-rune Gematria Primus from Cicada 3301's Liber Primus
GEMATRIA_PRIMUS: tuple[RuneEntry, ...] = (
    RuneEntry(0, "ᚠ", "F", ("F",), 2),
    RuneEntry(1, "ᚢ", "U", ("U", "V"), 3),
    RuneEntry(2, "ᚦ", "TH", ("TH",), 5),
    RuneEntry(3, "ᚩ", "O", ("O",), 7),
    RuneEntry(4, "ᚱ", "R", ("R",), 11),
    RuneEntry(5, "ᚳ", "C", ("C", "K"), 13),
    RuneEntry(6, "ᚷ", "G", ("G",), 17),
    RuneEntry(7, "ᚹ", "W", ("W",), 19),
    RuneEntry(8, "ᚻ", "H", ("H",), 23),
    RuneEntry(9, "ᚾ", "N", ("N",), 29),
    RuneEntry(10, "ᛁ", "I", ("I",), 31),
    RuneEntry(11, "ᛂ", "J", ("J",), 37),
    RuneEntry(12, "ᛇ", "EO", ("EO",), 41),
    RuneEntry(13, "ᛈ", "P", ("P",), 43),
    RuneEntry(14, "ᛉ", "X", ("X",), 47),
    RuneEntry(15, "ᛋ", "S", ("S", "Z"), 53),
    RuneEntry(16, "ᛏ", "T", ("T",), 59),
    RuneEntry(17, "ᛒ", "B", ("B",), 61),
    RuneEntry(18, "ᛖ", "E", ("E",), 67),
    RuneEntry(19, "ᛗ", "M", ("M",), 71),
    RuneEntry(20, "ᛚ", "L", ("L",), 73),
    RuneEntry(21, "ᛝ", "ING", ("ING", "NG"), 79),
    RuneEntry(22, "ᛟ", "OE", ("OE",), 83),
    RuneEntry(23, "ᛞ", "D", ("D",), 89),
    RuneEntry(24, "ᚪ", "A", ("A",), 97),
    RuneEntry(25, "ᚫ", "AE", ("AE",), 101),
    RuneEntry(26, "ᚣ", "Y", ("Y",), 103),
    RuneEntry(27, "ᛡ", "IA", ("IA", "IO"), 107),
    RuneEntry(28, "ᛠ", "EA", ("EA",), 109),
)

# Common Unicode variants found in online Liber Primus transcriptions
RUNE_VARIANTS: dict[str, str] = {
    "ᛄ": "ᛂ",  # alternate J rune (ger)
    "ᚸ": "ᚷ",
}


class GematriaTable:
    """Encapsulates a Gematria Primus rune alphabet (canonical or custom JSON)."""

    def __init__(self, entries: Iterable[RuneEntry] = GEMATRIA_PRIMUS) -> None:
        self.entries: tuple[RuneEntry, ...] = tuple(entries)
        self.size = len(self.entries)
        self.by_rune: dict[str, RuneEntry] = {e.rune: e for e in self.entries}
        self.by_index: dict[int, RuneEntry] = {e.index: e for e in self.entries}
        self.alias_to_rune: dict[str, str] = {}
        for e in self.entries:
            for a in e.aliases:
                self.alias_to_rune[a.upper()] = e.rune
        self.max_alias_len = max((len(a) for a in self.alias_to_rune), default=1)

    def normalize_rune(self, ch: str) -> str:
        return RUNE_VARIANTS.get(ch, ch)

    def is_rune(self, ch: str) -> bool:
        return self.normalize_rune(ch) in self.by_rune

    def rune_to_index(self, ch: str) -> int | None:
        entry = self.by_rune.get(self.normalize_rune(ch))
        return entry.index if entry else None

    def runes_to_latin(self, text: str, word_sep: str = " ") -> str:
        out: list[str] = []
        for ch in text:
            norm = self.normalize_rune(ch)
            entry = self.by_rune.get(norm)
            if entry:
                out.append(entry.latin)
            elif ch == "•" or ch == "-":
                out.append(word_sep)
            elif ch == "⊹" or ch == ".":
                out.append(". ")
            else:
                out.append(ch)
        return "".join(out)

    def latin_to_runes(self, text: str, word_sep: str = "•") -> str:
        src = text.upper()
        out: list[str] = []
        i = 0
        n = len(src)
        while i < n:
            matched = False
            for length in range(min(self.max_alias_len, n - i), 0, -1):
                chunk = src[i : i + length]
                rune = self.alias_to_rune.get(chunk)
                if rune is not None:
                    out.append(rune)
                    i += length
                    matched = True
                    break
            if not matched:
                ch = src[i]
                if ch == " " and word_sep:
                    out.append(word_sep)
                else:
                    out.append(ch)
                i += 1
        return "".join(out)

    def parse_key_indices(self, key: str) -> list[int]:
        """Accept either a runic key or a Latin key and return Gematria indices."""
        cleaned = key.strip()
        if not cleaned:
            raise OperationError("Key cannot be empty.", code="invalid_key")
        if any(self.is_rune(c) for c in cleaned):
            indices = [self.rune_to_index(c) for c in cleaned]
            res = [i for i in indices if i is not None]
        else:
            runic = self.latin_to_runes(cleaned, word_sep="")
            res = [self.rune_to_index(c) for c in runic if self.is_rune(c)]
            res = [i for i in res if i is not None]
        if not res:
            raise OperationError("Key must contain valid runes or transliterable Latin letters.", code="invalid_key")
        return res


CANONICAL_TABLE = GematriaTable(GEMATRIA_PRIMUS)


def load_table(custom_json: str = "") -> GematriaTable:
    raw = (custom_json or "").strip()
    if not raw:
        return CANONICAL_TABLE
    try:
        data = json.loads(raw)
        if not isinstance(data, list) or len(data) < 2:
            raise ValueError("Expected a JSON array of at least 2 rune objects.")
        entries: list[RuneEntry] = []
        for idx, item in enumerate(data):
            rune = str(item["rune"])
            latin = str(item["latin"]).upper()
            aliases = tuple(str(a).upper() for a in item.get("aliases", [latin]))
            prime = int(item.get("prime", idx))
            entries.append(RuneEntry(idx, rune, latin, aliases, prime))
        return GematriaTable(entries)
    except Exception as exc:
        raise OperationError(f"Invalid custom rune table JSON: {exc}", code="invalid_param") from exc


def is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n < 4:
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    limit = math.isqrt(n)
    i = 5
    while i <= limit:
        if n % i == 0 or n % (i + 2) == 0:
            return False
        i += 6
    return True


def generate_primes(count: int) -> list[int]:
    if count <= 0:
        return []
    primes: list[int] = []
    candidate = 2
    while len(primes) < count:
        if is_prime(candidate):
            primes.append(candidate)
        candidate += 1
    return primes


def count_runes(text: str) -> int:
    return sum(1 for ch in text if CANONICAL_TABLE.is_rune(ch))
