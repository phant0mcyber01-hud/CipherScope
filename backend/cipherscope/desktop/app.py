"""Zero-HTTP Native Desktop Application for CipherScope via PyWebView (Edge WebView2 IPC + Native OS Dialogs)."""

from __future__ import annotations

import base64
from pathlib import Path
import socket
import sys
from typing import Any

from cipherscope.analysis.detector import detect_input
from cipherscope.analysis.magic import run_magic
from cipherscope.analysis.stats import analyze_text
from cipherscope.core.limits import DEFAULT_MAGIC_TIMEOUT_MS, MAX_UPLOAD_BYTES, check_input_size
from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload
from cipherscope.files.inspector import inspect_file
from cipherscope.files.stego import analyze_stego
from cipherscope.pipeline.engine import run_pipeline
from cipherscope.storage.db import StorageDB

_STEGO_TYPES = {"PNG", "JPEG", "GIF87a", "GIF89a", "BMP", "WEBP", "WAV"}


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _find_free_port(preferred: int = 8765, host: str = "127.0.0.1") -> int:
    if preferred > 0:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex((host, preferred)) != 0:
                return preferred
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


class CipherScopeDesktopBridge:
    """In-process Python <-> WebView2 IPC bridge (zero FastAPI/Uvicorn HTTP overhead)."""

    def __init__(self, db_path: Path | None = None) -> None:
        self._reg = initialize_registry()
        self._db = StorageDB(db_path=db_path)
        self._window: Any = None
        self._last_binary_path: Path | None = None

    def attach_window(self, window: Any) -> None:
        self._window = window

    def is_desktop_ipc(self) -> bool:
        return True

    def get_operations(self) -> dict[str, Any]:
        return {
            "operations": self._reg.to_metadata_list(),
            "plugins": self._reg.plugin_report,
        }

    def reload_plugins(self) -> dict[str, Any]:
        initialize_registry(force_reload_plugins=True)
        return {
            "operations": self._reg.to_metadata_list(),
            "plugins": self._reg.plugin_report,
        }

    def run_pipeline(self, input_text: str, steps: list[dict[str, Any]]) -> dict[str, Any]:
        return run_pipeline(DataPayload.from_text(input_text), steps)

    def analyze(self, input_text: str, language: str = "auto") -> dict[str, Any]:
        payload = DataPayload.from_text(input_text)
        return {
            "detections": detect_input(payload),
            "stats": analyze_text(payload, language=language),
        }

    def magic(
        self,
        input_text: str,
        language: str = "auto",
        timeout_ms: int = DEFAULT_MAGIC_TIMEOUT_MS,
    ) -> dict[str, Any]:
        return run_magic(
            DataPayload.from_text(input_text),
            max_results=12,
            timeout_ms=timeout_ms,
            depth=2,
            language=language,
        )

    def inspect_file_base64(
        self,
        filename: str,
        b64_data: str,
        min_string_len: int = 4,
        hex_bytes: int = 2048,
    ) -> dict[str, Any]:
        data = base64.b64decode(b64_data)
        self._last_binary_path = None
        return inspect_file(data, filename=filename, min_string_len=min_string_len, hex_bytes=hex_bytes)

    def stego_file_base64(
        self,
        filename: str,
        b64_data: str,
        channels: str = "RGB",
        bit_plane: int = 0,
        plane_channel: str = "R",
        max_bytes: int = 512,
    ) -> dict[str, Any]:
        data = base64.b64decode(b64_data)
        return analyze_stego(
            data,
            filename=filename,
            channels=channels,
            bit_plane=bit_plane,
            plane_channel=plane_channel,
            max_bytes=max_bytes,
            include_planes=True,
        )

    # --- Native OS File Dialogs (Direct Disk I/O, Zero Browser Upload) ---

    def pick_and_inspect_file(self, min_string_len: int = 4, hex_bytes: int = 2048) -> dict[str, Any] | None:
        if self._window is None:
            return None
        import webview  # type: ignore

        result = self._window.create_file_dialog(webview.OPEN_DIALOG, allow_multiple=False)
        if not result:
            return None
        picked = Path(result[0] if isinstance(result, (list, tuple)) else result)
        data = picked.read_bytes()
        check_input_size(data, limit=MAX_UPLOAD_BYTES, label="Selected file")
        self._last_binary_path = picked
        info = inspect_file(data, filename=picked.name, min_string_len=min_string_len, hex_bytes=hex_bytes)
        stego = None
        if info["file_type"] in _STEGO_TYPES:
            stego = analyze_stego(
                data,
                filename=picked.name,
                channels="RGB",
                bit_plane=0,
                plane_channel="R",
                max_bytes=512,
                include_planes=True,
            )
        return {"filename": picked.name, "inspect": info, "stego": stego}

    def refresh_last_stego(
        self,
        channels: str = "RGB",
        bit_plane: int = 0,
        plane_channel: str = "R",
        max_bytes: int = 512,
    ) -> dict[str, Any] | None:
        if self._last_binary_path is None or not self._last_binary_path.is_file():
            return None
        data = self._last_binary_path.read_bytes()
        return analyze_stego(
            data,
            filename=self._last_binary_path.name,
            channels=channels,
            bit_plane=bit_plane,
            plane_channel=plane_channel,
            max_bytes=max_bytes,
            include_planes=True,
        )

    def pick_text_file(self) -> dict[str, str] | None:
        if self._window is None:
            return None
        import webview  # type: ignore

        result = self._window.create_file_dialog(webview.OPEN_DIALOG, allow_multiple=False)
        if not result:
            return None
        picked = Path(result[0] if isinstance(result, (list, tuple)) else result)
        check_input_size(picked.read_bytes(), limit=MAX_UPLOAD_BYTES, label="Selected file")
        return {"filename": picked.name, "content": picked.read_text(encoding="utf-8", errors="replace")}

    def save_json_dialog(self, default_name: str, json_content: str) -> bool:
        if self._window is None:
            return False
        import webview  # type: ignore

        result = self._window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=default_name,
            file_types=("JSON Files (*.json)", "All files (*.*)"),
        )
        if not result:
            return False
        target = Path(result[0] if isinstance(result, (list, tuple)) else result)
        target.write_text(json_content, encoding="utf-8")
        return True

    # --- SQLite Storage ---

    def list_experiments(self, search: str = "") -> dict[str, Any]:
        return {"experiments": self._db.list_experiments(search=search, limit=100)}

    def create_experiment(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._db.create_experiment(
            title=str(payload.get("title", "Experiment")),
            recipe=list(payload.get("recipe") or []),
            input_text=str(payload.get("input_text", "")),
            output_preview=str(payload.get("output_preview", "")),
            notes=str(payload.get("notes", "")),
            tags=str(payload.get("tags", "")),
        )

    def update_experiment(self, exp_id: int, body: dict[str, Any]) -> dict[str, Any] | None:
        return self._db.update_experiment(
            int(exp_id),
            title=body.get("title"),
            notes=body.get("notes"),
            tags=body.get("tags"),
        )

    def delete_experiment(self, exp_id: int) -> dict[str, Any]:
        return {"deleted": self._db.delete_experiment(int(exp_id)), "id": int(exp_id)}

    def list_recipes(self) -> dict[str, Any]:
        return {"recipes": self._db.list_recipes(limit=100)}

    def create_recipe(self, name: str, description: str, recipe: list[dict[str, Any]]) -> dict[str, Any]:
        return self._db.create_recipe(name=name, recipe=recipe, description=description)

    def delete_recipe(self, recipe_id: int) -> dict[str, Any]:
        return {"deleted": self._db.delete_recipe(int(recipe_id)), "id": int(recipe_id)}


def launch_desktop(width: int = 1440, height: int = 900) -> int:
    """Launch CipherScope as a standalone native OS window with direct Python IPC (zero FastAPI/Uvicorn)."""
    dist_index = _repo_root() / "frontend" / "dist" / "index.html"
    if not dist_index.is_file():
        print(
            f"ERROR: Desktop UI bundle not found at {dist_index}. Run 'npm run build' in frontend/.",
            file=sys.stderr,
        )
        return 1

    import webview  # type: ignore

    bridge = CipherScopeDesktopBridge()
    window = webview.create_window(
        title="CipherScope",
        url=str(dist_index),
        js_api=bridge,
        width=width,
        height=height,
        min_size=(1024, 680),
        background_color="#0B0E13",
        text_select=True,
    )
    bridge.attach_window(window)

    if sys.platform == "win32":
        try:
            webview.start(gui="edgechromium", http_server=True, private_mode=False)
            return 0
        except Exception:
            pass
    webview.start(http_server=True, private_mode=False)
    return 0


def main_entry() -> int:
    return launch_desktop()


if __name__ == "__main__":
    raise SystemExit(main_entry())
