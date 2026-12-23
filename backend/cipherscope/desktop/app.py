"""Native desktop window wrapper for CipherScope using pywebview (Edge WebView2) with app-mode fallback."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser


def _find_free_port(preferred: int = 8765, host: str = "127.0.0.1") -> int:
    if preferred > 0:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, preferred)) != 0:
                return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


def _wait_for_server(url: str, timeout_sec: float = 8.0) -> bool:
    deadline = time.perf_counter() + timeout_sec
    while time.perf_counter() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.5) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.08)
    return False


def _launch_browser_app_fallback(url: str) -> bool:
    """Fallback to Edge or Chrome in chromeless --app mode if pywebview backend is unavailable."""
    candidates: list[str] = []
    if sys.platform == "win32":
        prog_files = [
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("LOCALAPPDATA", ""),
        ]
        rel_paths = [
            r"Microsoft\Edge\Application\msedge.exe",
            r"Google\Chrome\Application\chrome.exe",
        ]
        for base in prog_files:
            if not base:
                continue
            for rel in rel_paths:
                full = os.path.join(base, rel)
                if os.path.isfile(full):
                    candidates.append(full)
    for binary in ("msedge", "google-chrome", "chromium", "chrome"):
        found = shutil.which(binary)
        if found:
            candidates.append(found)

    for exe in candidates:
        try:
            proc = subprocess.Popen([exe, f"--app={url}", "--window-size=1440,900"])
            proc.wait()
            return True
        except Exception:
            continue

    webbrowser.open(url)
    return False


def launch_desktop(host: str = "127.0.0.1", port: int = 0, width: int = 1440, height: int = 900) -> int:
    import uvicorn

    chosen_port = port if port > 0 else _find_free_port(8765, host=host)
    config = uvicorn.Config(
        "cipherscope.api.app:app",
        host=host,
        port=chosen_port,
        log_level="warning",
        access_log=False,
    )
    server = uvicorn.Server(config)

    thread = threading.Thread(target=server.run, name="cipherscope-api", daemon=True)
    thread.start()

    health_url = f"http://{host}:{chosen_port}/api/health"
    app_url = f"http://{host}:{chosen_port}/?mode=desktop"
    if not _wait_for_server(health_url, timeout_sec=10.0):
        print("ERROR: CipherScope backend failed to start in time.", file=sys.stderr)
        server.should_exit = True
        return 1

    try:
        import webview  # type: ignore

        webview.create_window(
            title="CipherScope — Cryptanalysis Workbench",
            url=app_url,
            width=width,
            height=height,
            min_size=(1024, 680),
            background_color="#0A0E14",
            text_select=True,
        )
        try:
            if sys.platform == "win32":
                webview.start(gui="edgechromium", private_mode=False)
            else:
                webview.start(private_mode=False)
        except Exception:
            webview.start(private_mode=False)
    except Exception as exc:
        print(f"Native WebView unavailable ({exc}); opening frameless browser app window...", file=sys.stderr)
        launched_blocking = _launch_browser_app_fallback(app_url)
        if not launched_blocking:
            print(f"CipherScope running at {app_url} — press Ctrl+C to stop.")
            try:
                while thread.is_alive():
                    time.sleep(0.5)
            except KeyboardInterrupt:
                pass
    finally:
        server.should_exit = True
        thread.join(timeout=2.0)

    return 0
