"""Tests for the interactive Textual TUI, Zero-HTTP Desktop IPC bridge, and C-optimized XOR."""

from __future__ import annotations

import asyncio
import base64
import io
from pathlib import Path
import warnings

import pytest
import webview
from PIL import Image

import cipherscope
from cipherscope.ciphers.classic import fast_xor_bytes
from cipherscope.cli.main import main as cli_main
from cipherscope.desktop.app import (
    CipherScopeDesktopBridge,
    _find_free_port,
    _open_dialog_mode,
    _save_dialog_mode,
)
from cipherscope.tui.app import CipherScopeTUI


def _make_lsb_png_bytes(secret: bytes = b"TUI_STEGO_OK\x00") -> bytes:
    img = Image.new("RGB", (32, 32), (90, 110, 130))
    bits = [(byte >> shift) & 1 for byte in secret for shift in range(7, -1, -1)]
    pixels = list(img.get_flattened_data() if hasattr(img, "get_flattened_data") else img.getdata())
    out_px = []
    bi = 0
    for r, g, b in pixels:
        if bi < len(bits):
            r = (r & ~1) | bits[bi]; bi += 1
        if bi < len(bits):
            g = (g & ~1) | bits[bi]; bi += 1
        if bi < len(bits):
            b = (b & ~1) | bits[bi]; bi += 1
        out_px.append((r, g, b))
    img.putdata(out_px)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_tui_pilot_full_flow_with_stego_and_undo(tmp_path: Path):
    stego_png = tmp_path / "sample_stego.png"
    stego_png.write_bytes(_make_lsb_png_bytes(b"TERMINAL_LSB_SECRET\x00"))

    async def _run():
        app = CipherScopeTUI()
        async with app.run_test(size=(130, 38)) as pilot:
            await pilot.pause()
            out = app.query_one("#output-text").text
            assert "The quick brown fox" in out

            # Cycle through samples cleanly (EN -> RU -> Base64+XOR -> Liber Primus)
            await pilot.press("f4")
            await pilot.pause()
            assert "Привет, мир!" in app.query_one("#output-text").text

            await pilot.press("f4")
            await pilot.pause()
            assert "CipherScope layered puzzle!" in app.query_one("#output-text").text

            await pilot.press("f4")
            await pilot.pause()
            assert "WELCOME WELCOME PILGRIM" in app.query_one("#output-text").text

            # Clear pipeline + Ctrl+Z Undo
            await pilot.press("ctrl+r")
            await pilot.pause()
            assert len(app.recipe) == 0
            await pilot.press("ctrl+z")
            await pilot.pause()
            assert len(app.recipe) == 1

            # Inspect LSB stego PNG directly inside Terminal TUI
            await pilot.press("f8")
            await pilot.pause()
            app.inspect_local_file(str(stego_png))
            assert app.last_lsb_ascii == "TERMINAL_LSB_SECRET"

            # Trigger Magic search and language toggle
            await pilot.press("f2")
            await pilot.pause()
            assert len(app.magic_candidates) >= 1

            await pilot.press("ctrl+l")
            await pilot.pause()
            assert app.lang == "en"

    asyncio.run(_run())


def test_zero_http_desktop_ipc_bridge(tmp_path: Path):
    bridge = CipherScopeDesktopBridge(db_path=tmp_path / "desktop_test.db")
    assert bridge.is_desktop_ipc() is True

    ops = bridge.get_operations()
    assert len(ops["operations"]) >= 52

    res = bridge.run_pipeline("KHOOR ZRUOG", [{"op_id": "caesar", "params": {"mode": "decrypt", "shift": 3}}])
    assert res["output"]["text"] == "HELLO WORLD"

    ana = bridge.analyze("ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ")
    assert any(d["kind"] == "liber_primus" for d in ana["detections"])

    mag = bridge.magic("KHOOR ZRUOG")
    assert any("HELLO WORLD" in r["output_preview"].upper() for r in mag["results"])

    png_b64 = base64.b64encode(_make_lsb_png_bytes(b"DESKTOP_IPC_LSB\x00")).decode("ascii")
    insp = bridge.inspect_file_base64("ipc.png", png_b64)
    assert insp["file_type"] == "PNG"
    st = bridge.stego_file_base64("ipc.png", png_b64)
    assert st["lsb"]["ascii_head"] == "DESKTOP_IPC_LSB"

    exp = bridge.create_experiment({"title": "IPC Exp", "input_text": "KHOOR", "recipe": [{"op_id": "rot13", "params": {}}]})
    assert len(bridge.list_experiments()["experiments"]) == 1
    assert bridge.delete_experiment(exp["id"])["deleted"] is True

    # Step errors are captured cleanly in result['errors'], while direct file/limit errors raise clean ValueError
    err_res = bridge.run_pipeline("ABC", [{"op_id": "hex_decode", "params": {}}])
    assert len(err_res["errors"]) == 1 and "even" in err_res["errors"][0]["message"].lower()

    with pytest.raises(ValueError, match="Could not open image"):
        bridge.stego_file_base64("bad.png", base64.b64encode(b"not_an_image").decode("ascii"))

    # Verify FileDialog enum resolution emits zero deprecation warnings on pywebview 6+
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        _ = _open_dialog_mode(webview)
        _ = _save_dialog_mode(webview)
        assert not any("deprecated" in str(w.message).lower() for w in caught)


def test_tui_lossless_binary_swap_and_version():
    assert cipherscope.__version__ == "0.2.0"

    async def _run():
        # XOR with 0xFF produces non-UTF8 raw binary bytes (0x80..0xDF)
        app = CipherScopeTUI(initial_text="Secret!")
        async with app.run_test(size=(130, 38)) as pilot:
            app.recipe = [
                {
                    "op_id": "xor",
                    "params": {"key": "ff", "key_format": "hex", "input_format": "raw", "output_format": "raw"},
                    "enabled": True,
                    "breakpoint": False,
                }
            ]
            app.action_bake()
            await pilot.pause()
            assert app.last_output_is_binary is True

            # F7 (Out -> In) must preserve exact binary stream via Hex + From Hex step
            await pilot.press("f7")
            await pilot.pause()
            assert len(app.recipe) == 1 and app.recipe[0]["op_id"] == "hex_decode"

            # Appending XOR 0xFF again recovers the exact original plaintext losslessly
            app.recipe.append(
                {
                    "op_id": "xor",
                    "params": {"key": "ff", "key_format": "hex", "input_format": "raw", "output_format": "raw"},
                    "enabled": True,
                    "breakpoint": False,
                }
            )
            app.action_bake()
            await pilot.pause()
            assert app.query_one("#output-text").text == "Secret!"

    asyncio.run(_run())


def test_fast_xor_multi_chunk_alignment_and_cli_banner():
    # Verify >32 KB payload with unaligned 7-byte key matches naive byte-by-byte XOR identically
    payload = (b"CipherScope High-Speed Stream Test! 0123456789 " * 900)  # ~42.3 KB
    key = b"CICADA7"
    expected = bytes(b ^ key[i % len(key)] for i, b in enumerate(payload))
    assert fast_xor_bytes(payload, key) == expected
    assert fast_xor_bytes(payload, b"\x42") == bytes(b ^ 0x42 for b in payload)

    assert cli_main([]) == 0
    assert cli_main(["list", "--json"]) == 0
    port = _find_free_port(preferred=0)
    assert isinstance(port, int) and port > 0
