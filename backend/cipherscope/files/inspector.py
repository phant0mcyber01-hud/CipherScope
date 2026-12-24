"""File inspector: signatures, embedded files, metadata, hashes, entropy profile, strings, hex dump."""

from __future__ import annotations

import hashlib
import io
import re
import struct
import wave
from typing import Any

from PIL import ExifTags, Image

from cipherscope.analysis.stats import shannon_entropy_bytes
from cipherscope.core.limits import MAX_HEX_DUMP_BYTES, MAX_STRINGS_COUNT, MAX_UPLOAD_BYTES, check_input_size

SIGNATURES: list[tuple[bytes, int, str, str]] = [
    (b"\x89PNG\r\n\x1a\n", 0, "PNG", "image/png"),
    (b"\xff\xd8\xff", 0, "JPEG", "image/jpeg"),
    (b"GIF87a", 0, "GIF87a", "image/gif"),
    (b"GIF89a", 0, "GIF89a", "image/gif"),
    (b"BM", 0, "BMP", "image/bmp"),
    (b"%PDF-", 0, "PDF", "application/pdf"),
    (b"PK\x03\x04", 0, "ZIP / Office / JAR", "application/zip"),
    (b"PK\x05\x06", 0, "ZIP (empty archive)", "application/zip"),
    (b"\x1f\x8b\x08", 0, "GZIP", "application/gzip"),
    (b"7z\xbc\xaf\x27\x1c", 0, "7-Zip Archive", "application/x-7z-compressed"),
    (b"Rar!\x1a\x07", 0, "RAR Archive", "application/vnd.rar"),
    (b"\x7fELF", 0, "ELF Executable", "application/x-elf"),
    (b"MZ", 0, "PE / Windows Executable", "application/x-dosexec"),
    (b"OggS", 0, "OGG Audio", "audio/ogg"),
    (b"ID3", 0, "MP3 Audio (ID3)", "audio/mpeg"),
    (b"SQLite format 3\x00", 0, "SQLite Database", "application/x-sqlite3"),
]

EMBEDDED_TARGETS: list[tuple[bytes, str]] = [
    (b"\x89PNG\r\n\x1a\n", "PNG image"),
    (b"\xff\xd8\xff\xe0", "JPEG image (JFIF)"),
    (b"\xff\xd8\xff\xe1", "JPEG image (EXIF)"),
    (b"PK\x03\x04", "ZIP archive"),
    (b"%PDF-", "PDF document"),
    (b"\x1f\x8b\x08", "GZIP stream"),
    (b"7z\xbc\xaf\x27\x1c", "7-Zip archive"),
    (b"Rar!\x1a\x07", "RAR archive"),
    (b"SQLite format 3\x00", "SQLite DB"),
    (b"GIF89a", "GIF image"),
    (b"RIFF", "RIFF container (WAV/WEBP/AVI)"),
]


def detect_file_type(data: bytes) -> dict[str, str]:
    if len(data) >= 12 and data[:4] == b"RIFF":
        subtype = data[8:12]
        if subtype == b"WEBP":
            return {"type": "WEBP", "mime": "image/webp"}
        if subtype == b"WAVE":
            return {"type": "WAV", "mime": "audio/wav"}
        if subtype == b"AVI ":
            return {"type": "AVI", "mime": "video/x-msvideo"}
        return {"type": "RIFF", "mime": "application/octet-stream"}

    for magic, offset, name, mime in SIGNATURES:
        if data[offset : offset + len(magic)] == magic:
            return {"type": name, "mime": mime}

    # Check MP3 frame sync
    if len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0:
        return {"type": "MP3 (sync frame)", "mime": "audio/mpeg"}

    # Check plain text heuristic
    sample = data[:4096]
    if sample and not b"\x00" in sample:
        try:
            sample.decode("utf-8")
            return {"type": "UTF-8 Text", "mime": "text/plain"}
        except UnicodeDecodeError:
            pass
    return {"type": "Unknown / Binary", "mime": "application/octet-stream"}


def scan_embedded_signatures(data: bytes, max_hits: int = 25) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    for magic, desc in EMBEDDED_TARGETS:
        start = 1  # ignore primary header at offset 0
        while len(hits) < max_hits:
            idx = data.find(magic, start)
            if idx == -1:
                break
            hits.append(
                {
                    "offset": idx,
                    "offset_hex": f"0x{idx:06x}",
                    "signature": desc,
                    "magic_hex": magic.hex(" "),
                }
            )
            start = idx + len(magic)
    hits.sort(key=lambda h: h["offset"])
    return hits[:max_hits]


def _extract_png_text_chunks(data: bytes) -> dict[str, str]:
    meta: dict[str, str] = {}
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return meta
    pos = 8
    total = len(data)
    while pos + 12 <= total:
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        if pos + 12 + length > total:
            break
        ctype = data[pos + 4 : pos + 8]
        chunk_data = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"tEXt" and b"\x00" in chunk_data:
            k, v = chunk_data.split(b"\x00", 1)
            meta[f"PNG:{k.decode('latin-1', errors='replace')}"] = v.decode("latin-1", errors="replace")[:500]
        elif ctype == b"iTXt" and b"\x00" in chunk_data:
            parts = chunk_data.split(b"\x00", 5)
            if len(parts) >= 2:
                key = parts[0].decode("utf-8", errors="replace")
                val = parts[-1].decode("utf-8", errors="replace")
                meta[f"PNG:{key}"] = val[:500]
        elif ctype == b"IEND":
            break
    return meta


def extract_metadata(data: bytes, file_type: str) -> dict[str, str]:
    meta: dict[str, str] = {}
    if file_type in ("PNG", "JPEG", "GIF87a", "GIF89a", "BMP", "WEBP"):
        try:
            with Image.open(io.BytesIO(data)) as img:
                meta["format"] = str(img.format)
                meta["mode"] = str(img.mode)
                meta["dimensions"] = f"{img.width} × {img.height}"
                for k, v in img.info.items():
                    if isinstance(v, (str, int, float)):
                        meta[str(k)] = str(v)[:300]
                exif = img.getexif()
                if exif:
                    for tag_id, val in list(exif.items())[:25]:
                        tag_name = ExifTags.TAGS.get(tag_id, f"EXIF_{tag_id}")
                        meta[f"EXIF:{tag_name}"] = str(val)[:300]
        except Exception:
            pass
        if file_type == "PNG":
            meta.update(_extract_png_text_chunks(data))
    elif file_type == "WAV":
        try:
            with wave.open(io.BytesIO(data), "rb") as w:
                meta["channels"] = str(w.getnchannels())
                meta["sample_width_bytes"] = str(w.getsampwidth())
                meta["sample_rate_hz"] = str(w.getframerate())
                meta["frames"] = str(w.getnframes())
                dur = w.getnframes() / max(1, w.getframerate())
                meta["duration_sec"] = f"{dur:.3f}"
        except Exception:
            pass
    return meta


def extract_strings(data: bytes, min_length: int = 4, max_count: int = 250) -> list[dict[str, Any]]:
    mlen = max(2, min(int(min_length), 64))
    limit = max(1, min(int(max_count), MAX_STRINGS_COUNT))
    pattern = re.compile(rb"[ -~]{" + str(mlen).encode("ascii") + rb",}")
    found: list[dict[str, Any]] = []
    for match in pattern.finditer(data):
        found.append(
            {
                "offset": match.start(),
                "offset_hex": f"0x{match.start():06x}",
                "value": match.group(0).decode("ascii", errors="replace")[:300],
            }
        )
        if len(found) >= limit:
            break
    return found


def format_hex_dump(data: bytes, max_bytes: int = 2048, width: int = 16) -> str:
    cap = min(len(data), max(16, min(int(max_bytes), MAX_HEX_DUMP_BYTES)))
    lines: list[str] = []
    for offset in range(0, cap, width):
        chunk = data[offset : offset + width]
        hex_part = " ".join(f"{b:02x}" for b in chunk)
        ascii_part = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        lines.append(f"{offset:08x}  {hex_part:<{width * 3 - 1}}  |{ascii_part}|")
    return "\n".join(lines)


def entropy_profile(data: bytes, buckets: int = 32) -> list[dict[str, Any]]:
    if not data:
        return []
    count = min(buckets, max(1, len(data) // 16))
    step = max(1, len(data) // count)
    profile: list[dict[str, Any]] = []
    for idx in range(0, len(data), step):
        chunk = data[idx : idx + step]
        if not chunk:
            continue
        profile.append(
            {
                "offset": idx,
                "size": len(chunk),
                "entropy": round(shannon_entropy_bytes(chunk), 3),
            }
        )
        if len(profile) >= buckets:
            break
    return profile


def inspect_file(data: bytes, filename: str = "upload.bin", min_string_len: int = 4, hex_bytes: int = 2048) -> dict[str, Any]:
    check_input_size(data, limit=MAX_UPLOAD_BYTES, label="Uploaded file")
    ft = detect_file_type(data)
    metadata = extract_metadata(data, ft["type"])
    embedded = scan_embedded_signatures(data)
    strings = extract_strings(data, min_length=min_string_len)
    entropy = round(shannon_entropy_bytes(data), 4)

    return {
        "filename": filename,
        "size_bytes": len(data),
        "file_type": ft["type"],
        "mime_type": ft["mime"],
        "hashes": {
            "md5": hashlib.md5(data).hexdigest(),
            "sha1": hashlib.sha1(data).hexdigest(),
            "sha256": hashlib.sha256(data).hexdigest(),
        },
        "entropy": entropy,
        "entropy_profile": entropy_profile(data, buckets=32),
        "metadata": metadata,
        "embedded_signatures": embedded,
        "strings": strings,
        "hex_dump": format_hex_dump(data, max_bytes=hex_bytes),
        "hex_truncated": len(data) > hex_bytes,
    }
