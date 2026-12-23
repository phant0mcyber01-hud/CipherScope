"""Tests for the interactive Textual TUI, Rich CLI, and Desktop helper utilities."""

from __future__ import annotations

import asyncio

from cipherscope.cli.main import main as cli_main
from cipherscope.desktop.app import _find_free_port
from cipherscope.tui.app import CipherScopeTUI


def test_tui_pilot_full_flow():
    async def _run():
        app = CipherScopeTUI()
        async with app.run_test(size=(130, 38)) as pilot:
            await pilot.pause()
            out = app.query_one("#output-text").text
            assert "The quick brown fox" in out

            # Cycle through all samples cleanly (EN -> RU -> Base64+XOR -> Liber Primus)
            await pilot.press("f4")
            await pilot.pause()
            assert "Привет, мир!" in app.query_one("#output-text").text

            await pilot.press("f4")
            await pilot.pause()
            assert "CipherScope layered puzzle!" in app.query_one("#output-text").text

            await pilot.press("f4")
            await pilot.pause()
            assert "WELCOME WELCOME PILGRIM" in app.query_one("#output-text").text

            # Trigger Magic search and language toggle
            await pilot.press("f2")
            await pilot.pause()
            assert len(app.magic_candidates) >= 1

            await pilot.press("ctrl+l")
            await pilot.pause()
            assert app.lang == "en"

    asyncio.run(_run())


def test_cli_banner_and_desktop_port_helper():
    assert cli_main([]) == 0
    assert cli_main(["list", "--json"]) == 0
    port = _find_free_port(preferred=0)
    assert isinstance(port, int) and port > 0
