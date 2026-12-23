"""Ordered transformation pipeline engine with breakpoints, timing, and JSON recipes."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from cipherscope.core.limits import check_input_size, check_pipeline_length
from cipherscope.core.registry import registry
from cipherscope.core.types import DataPayload, OperationError


@dataclass(slots=True)
class PipelineStep:
    op_id: str
    params: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    breakpoint: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "op_id": self.op_id,
            "params": self.params,
            "enabled": self.enabled,
            "breakpoint": self.breakpoint,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PipelineStep":
        return cls(
            op_id=str(data["op_id"]),
            params=dict(data.get("params") or {}),
            enabled=bool(data.get("enabled", True)),
            breakpoint=bool(data.get("breakpoint", False)),
        )


def run_pipeline(payload: DataPayload, steps: list[PipelineStep | dict[str, Any]]) -> dict[str, Any]:
    check_input_size(payload.raw, label="Input")
    check_pipeline_length(len(steps))

    parsed_steps = [s if isinstance(s, PipelineStep) else PipelineStep.from_dict(s) for s in steps]
    current = payload
    trace: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    stopped_at_breakpoint: int | None = None
    total_start = time.perf_counter()

    for idx, step in enumerate(parsed_steps):
        if not step.enabled:
            trace.append(
                {
                    "index": idx,
                    "op_id": step.op_id,
                    "name": registry.get(step.op_id).name if registry.has(step.op_id) else step.op_id,
                    "status": "skipped",
                    "elapsed_ms": 0.0,
                    "byte_length": len(current.raw),
                    "preview": current.preview_text(400),
                    "hex_preview": current.to_hex(limit=64),
                    "is_binary": current.is_binary(),
                    "meta": {},
                    "error": None,
                }
            )
            continue

        t0 = time.perf_counter()
        try:
            spec = registry.get(step.op_id)
            resolved = spec.resolve_params(step.params)
            out = spec.fn(current, resolved)
            check_input_size(out.payload.raw, label=f"Step {idx + 1} ({spec.id}) output")
            current = out.payload
            elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
            trace.append(
                {
                    "index": idx,
                    "op_id": step.op_id,
                    "name": spec.name,
                    "status": "ok",
                    "elapsed_ms": elapsed,
                    "byte_length": len(current.raw),
                    "preview": current.preview_text(400),
                    "hex_preview": current.to_hex(limit=64),
                    "is_binary": current.is_binary(),
                    "meta": out.meta,
                    "error": None,
                }
            )
            if step.breakpoint:
                stopped_at_breakpoint = idx
                break
        except OperationError as exc:
            elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
            err_info = {"index": idx, "op_id": step.op_id, "message": exc.message, "code": exc.code}
            errors.append(err_info)
            trace.append(
                {
                    "index": idx,
                    "op_id": step.op_id,
                    "name": registry.get(step.op_id).name if registry.has(step.op_id) else step.op_id,
                    "status": "error",
                    "elapsed_ms": elapsed,
                    "byte_length": len(current.raw),
                    "preview": current.preview_text(400),
                    "hex_preview": current.to_hex(limit=64),
                    "is_binary": current.is_binary(),
                    "meta": {},
                    "error": exc.message,
                }
            )
            break
        except Exception as exc:
            elapsed = round((time.perf_counter() - t0) * 1000.0, 3)
            msg = f"Unexpected error in '{step.op_id}': {exc}"
            errors.append({"index": idx, "op_id": step.op_id, "message": msg, "code": "internal_error"})
            trace.append(
                {
                    "index": idx,
                    "op_id": step.op_id,
                    "name": step.op_id,
                    "status": "error",
                    "elapsed_ms": elapsed,
                    "byte_length": len(current.raw),
                    "preview": current.preview_text(400),
                    "hex_preview": current.to_hex(limit=64),
                    "is_binary": current.is_binary(),
                    "meta": {},
                    "error": msg,
                }
            )
            break

    total_ms = round((time.perf_counter() - total_start) * 1000.0, 3)
    return {
        "output": current.to_dict(),
        "steps": trace,
        "errors": errors,
        "stopped_at_breakpoint": stopped_at_breakpoint,
        "elapsed_ms": total_ms,
    }


def export_recipe(steps: list[PipelineStep | dict[str, Any]], name: str = "CipherScope Recipe") -> str:
    parsed = [s.to_dict() if isinstance(s, PipelineStep) else PipelineStep.from_dict(s).to_dict() for s in steps]
    doc = {"format": "cipherscope-recipe/v1", "name": name, "steps": parsed}
    return json.dumps(doc, indent=2, ensure_ascii=False)


def import_recipe(raw_json: str) -> tuple[str, list[PipelineStep]]:
    try:
        doc = json.loads(raw_json)
        if isinstance(doc, list):
            return "Imported Recipe", [PipelineStep.from_dict(s) for s in doc]
        if isinstance(doc, dict) and isinstance(doc.get("steps"), list):
            return str(doc.get("name", "Imported Recipe")), [PipelineStep.from_dict(s) for s in doc["steps"]]
        raise ValueError("Expected a recipe object with a 'steps' list.")
    except Exception as exc:
        raise OperationError(f"Invalid recipe JSON: {exc}", code="invalid_recipe") from exc
