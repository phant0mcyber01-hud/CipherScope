"""Dynamic plugin discovery from the project plugins/ folder."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from cipherscope.core.registry import OperationRegistry
from cipherscope.core.types import OperationSpec


def default_plugins_dir() -> Path:
    # backend/cipherscope/plugins/loader.py -> repo root / plugins
    return Path(__file__).resolve().parents[3] / "plugins"


def load_plugins(reg: OperationRegistry, plugins_dir: Path | None = None) -> dict[str, Any]:
    directory = plugins_dir or default_plugins_dir()
    report: dict[str, Any] = {"directory": str(directory), "loaded": [], "failed": []}
    if not directory.exists() or not directory.is_dir():
        return report

    for path in sorted(directory.glob("*.py")):
        if path.name.startswith("_"):
            continue
        module_name = f"cipherscope_plugin_{path.stem}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, path)
            if spec is None or spec.loader is None:
                raise ImportError("Could not create module spec.")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            ops = getattr(module, "PLUGIN_OPERATIONS", [])
            if not isinstance(ops, list):
                raise TypeError("PLUGIN_OPERATIONS must be a list of OperationSpec objects.")
            registered_ids: list[str] = []
            for op in ops:
                if not isinstance(op, OperationSpec):
                    raise TypeError(f"Expected OperationSpec, got {type(op).__name__}.")
                op.source = "plugin"
                reg.register(op)
                registered_ids.append(op.id)
            report["loaded"].append({"file": path.name, "operations": registered_ids})
        except Exception as exc:
            report["failed"].append({"file": path.name, "error": str(exc)})
    return report
