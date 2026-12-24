"""Steganography analysis: image LSB extraction, visual bit-planes, and WAV PCM LSB."""

from __future__ import annotations

import base64
import io
import wave
from typing import Any

from PIL import Image

from cipherscope.core.limits import MAX_UPLOAD_BYTES, check_input_size
from cipherscope.core.types import OperationError
from cipherscope.files.inspector import detect_file_type

# Guard against malicious decompression-bomb images
Image.MAX_IMAGE_PIXELS = 40_000_000


def _bits_to_bytes(bits: list[int], msb_first: bool = True) -> bytes:
    out = bytearray()
    for i in range(0, len(bits) - 7, 8):
        val = 0
        if msb_first:
            for b in bits[i : i + 8]:
                val = (val << 1) | b
        else:
            for j, b in enumerate(bits[i : i + 8]):
                val |= b << j
        out.append(val)
    return bytes(out)


def _preview_extracted(data: bytes) -> dict[str, Any]:
    # Trim preview before huge runs of zeros if desired, keep raw hex too
    printable_chars = sum(1 for b in data[:512] if 32 <= b <= 126 or b in (9, 10, 13))
    printable_ratio = round(printable_chars / max(1, min(len(data), 512)), 3)
    text_preview = "".join(chr(b) if 32 <= b <= 126 or b in (9, 10, 13) else "." for b in data[:1024])
    # Extract leading readable ASCII before null terminator
    null_pos = data.find(b"\x00")
    before_null = data[:null_pos] if null_pos > 0 else data[:256]
    ascii_head = ""
    if before_null and all(32 <= b <= 126 or b in (9, 10, 13) for b in before_null[: min(len(before_null), 4096)]):
        ascii_head = before_null.decode("ascii", errors="replace")
    return {
        "byte_length": len(data),
        "printable_ratio": printable_ratio,
        "ascii_head": ascii_head,
        "text_preview": text_preview,
        "hex_preview": data[:256].hex(" "),
    }


def extract_image_lsb(
    data: bytes,
    channels: str = "RGB",
    bit_plane: int = 0,
    max_bytes: int = 512,
    msb_first: bool = True,
) -> dict[str, Any]:
    check_input_size(data, limit=MAX_UPLOAD_BYTES, label="Image file")
    bit = max(0, min(7, int(bit_plane)))
    cap_bytes = max(16, min(int(max_bytes), 16384))
    needed_bits = cap_bytes * 8

    try:
        img = Image.open(io.BytesIO(data))
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "A" in channels.upper() else "RGB")
    except Exception as exc:
        raise OperationError(f"Could not open image for LSB analysis: {exc}", code="invalid_image") from exc

    ch_order = channels.upper()
    bands = img.getbands()
    num_bands = len(bands)
    mode_map = {"R": 0, "G": 1, "B": 2, "A": 3}
    selected = [mode_map[c] for c in ch_order if c in mode_map and mode_map[c] < num_bands]
    if not selected:
        selected = list(range(min(3, num_bands)))

    # Decode only the top scanlines required for needed_bits (avoids 16M-tuple allocation on 4K images)
    bits_per_row = max(1, img.width * len(selected))
    rows_needed = min(img.height, (needed_bits // bits_per_row) + 2)
    cropped = img.crop((0, 0, img.width, rows_needed))
    raw_bytes = cropped.tobytes()

    bits: list[int] = []
    append_bit = bits.append
    mask = 1 << bit
    for px_offset in range(0, len(raw_bytes), num_bands):
        for ci in selected:
            append_bit(1 if (raw_bytes[px_offset + ci] & mask) else 0)
        if len(bits) >= needed_bits:
            break

    extracted = _bits_to_bytes(bits[:needed_bits], msb_first=msb_first)
    return {
        "kind": "image_lsb",
        "width": img.width,
        "height": img.height,
        "mode": img.mode,
        "channels": ch_order,
        "bit_plane": bit,
        **_preview_extracted(extracted),
    }


def render_bit_planes(data: bytes, channel: str = "R", max_dim: int = 320) -> list[dict[str, Any]]:
    """Render 8 bit-plane PNG data URLs (LSB plane 0 .. MSB plane 7) for visual stego inspection."""
    check_input_size(data, limit=MAX_UPLOAD_BYTES, label="Image file")
    try:
        img = Image.open(io.BytesIO(data)).convert("RGBA")
    except Exception as exc:
        raise OperationError(f"Could not open image for bit-plane rendering: {exc}", code="invalid_image") from exc

    # Resize down gently for fast preview delivery
    if max(img.width, img.height) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.NEAREST)

    ch_upper = channel.upper()
    ch_idx = {"R": 0, "G": 1, "B": 2, "A": 3}.get(ch_upper, 0)
    planes: list[dict[str, Any]] = []

    if ch_upper == "ALL":
        rgb = img.convert("RGB")
        for bit in range(8):
            lut = [255 if ((v >> bit) & 1) else 0 for v in range(256)]
            plane_img = rgb.point(lut * 3)
            buf = io.BytesIO()
            plane_img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            planes.append({"plane": bit, "channel": "ALL", "data_url": f"data:image/png;base64,{b64}"})
    else:
        band = img.getchannel(ch_idx)
        for bit in range(8):
            lut = [255 if ((v >> bit) & 1) else 0 for v in range(256)]
            plane_img = band.point(lut)
            buf = io.BytesIO()
            plane_img.save(buf, format="PNG")
            b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            planes.append({"plane": bit, "channel": ch_upper, "data_url": f"data:image/png;base64,{b64}"})
    return planes


def extract_wav_lsb(data: bytes, max_bytes: int = 512, msb_first: bool = True) -> dict[str, Any]:
    check_input_size(data, limit=MAX_UPLOAD_BYTES, label="WAV file")
    cap_bytes = max(16, min(int(max_bytes), 16384))
    needed_bits = cap_bytes * 8

    try:
        with wave.open(io.BytesIO(data), "rb") as w:
            sampwidth = w.getsampwidth()
            channels = w.getnchannels()
            framerate = w.getframerate()
            frames_needed = min(w.getnframes(), (needed_bits // max(1, channels)) + 16)
            raw_frames = w.readframes(frames_needed)
    except Exception as exc:
        raise OperationError(f"Could not parse WAV audio for LSB analysis: {exc}", code="invalid_audio") from exc

    bits: list[int] = []
    if sampwidth == 1:
        for b in raw_frames:
            bits.append(b & 1)
            if len(bits) >= needed_bits:
                break
    elif sampwidth == 2:
        # Little-endian 16-bit PCM: LSB is bit 0 of the first byte of each sample
        for i in range(0, len(raw_frames), 2):
            bits.append(raw_frames[i] & 1)
            if len(bits) >= needed_bits:
                break
    else:
        for i in range(0, len(raw_frames), sampwidth):
            bits.append(raw_frames[i] & 1)
            if len(bits) >= needed_bits:
                break

    extracted = _bits_to_bytes(bits[:needed_bits], msb_first=msb_first)
    return {
        "kind": "wav_lsb",
        "sample_width_bytes": sampwidth,
        "channels": channels,
        "sample_rate_hz": framerate,
        **_preview_extracted(extracted),
    }


def analyze_stego(
    data: bytes,
    filename: str = "upload.bin",
    channels: str = "RGB",
    bit_plane: int = 0,
    plane_channel: str = "R",
    max_bytes: int = 512,
    include_planes: bool = True,
) -> dict[str, Any]:
    ft = detect_file_type(data)
    if ft["type"] == "WAV":
        lsb = extract_wav_lsb(data, max_bytes=max_bytes)
        return {"filename": filename, "file_type": ft["type"], "lsb": lsb, "bit_planes": []}

    lsb = extract_image_lsb(data, channels=channels, bit_plane=bit_plane, max_bytes=max_bytes)
    planes = render_bit_planes(data, channel=plane_channel) if include_planes else []
    return {"filename": filename, "file_type": ft["type"], "lsb": lsb, "bit_planes": planes}
