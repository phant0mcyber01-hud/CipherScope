"""Core types, payload abstraction, and operation specifications."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable


class OperationCategory(str, Enum):
    ENCODER = "encoder"
    UTILITY = "utility"
    CIPHER_CLASSIC = "cipher_classic"
    CIPHER_ADVANCED = "cipher_advanced"
    CIPHER_MODERN = "cipher_modern"
    HASH = "hash"
    LIBER_PRIMUS = "liber_primus"
    PLUGIN = "plugin"


class OperationError(Exception):
    """Safe, structured user-facing error raised by operations or pipelines."""

    def __init__(self, message: str, code: str = "operation_error") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


@dataclass(slots=True)
class DataPayload:
    """Binary-safe data container passed between CipherScope operations."""

    raw: bytes
    encoding: str = "utf-8"

    @classmethod
    def from_text(cls, text: str, encoding: str = "utf-8") -> "DataPayload":
        return cls(raw=text.encode(encoding), encoding=encoding)

    @classmethod
    def from_bytes(cls, data: bytes, encoding: str = "utf-8") -> "DataPayload":
        return cls(raw=bytes(data), encoding=encoding)

    @classmethod
    def from_base64(cls, b64: str, encoding: str = "utf-8") -> "DataPayload":
        try:
            raw = base64.b64decode(b64, validate=False)
        except Exception as exc:
            raise OperationError(f"Invalid base64 input payload: {exc}", code="invalid_input") from exc
        return cls(raw=raw, encoding=encoding)

    def as_text(self, strict: bool = False) -> str:
        if strict:
            try:
                return self.raw.decode(self.encoding)
            except UnicodeDecodeError as exc:
                raise OperationError(
                    f"Data cannot be decoded as {self.encoding}: {exc}",
                    code="decode_error",
                ) from exc
        return self.raw.decode(self.encoding, errors="replace")

    def is_binary(self) -> bool:
        if not self.raw:
            return False
        if b"\x00" in self.raw:
            return True
        try:
            decoded = self.raw.decode(self.encoding)
        except UnicodeDecodeError:
            return True
        # Count non-printable control chars (excluding whitespace)
        control = sum(1 for ch in decoded if ord(ch) < 32 and ch not in "\t\n\r")
        return control > max(2, int(len(decoded) * 0.05))

    def to_hex(self, limit: int | None = None, sep: str = " ") -> str:
        data = self.raw if limit is None else self.raw[:limit]
        if not sep:
            return data.hex()
        return sep.join(f"{b:02x}" for b in data)

    def to_base64(self) -> str:
        return base64.b64encode(self.raw).decode("ascii")

    def preview_text(self, max_chars: int = 4000) -> str:
        if self.is_binary():
            # Show printable ASCII dots representation for previews
            sample = self.raw[:max_chars]
            chars = []
            for b in sample:
                if 32 <= b <= 126 or b in (9, 10, 13):
                    chars.append(chr(b))
                else:
                    chars.append(".")
            out = "".join(chars)
            return out + ("..." if len(self.raw) > max_chars else "")
        text = self.as_text(strict=False)
        if len(text) > max_chars:
            return text[:max_chars] + "..."
        return text

    def to_dict(self, max_text_chars: int = 200_000, max_hex_bytes: int = 8192) -> dict[str, Any]:
        is_bin = self.is_binary()
        text = self.as_text(strict=False)
        truncated = len(text) > max_text_chars
        if truncated:
            text = text[:max_text_chars]
        return {
            "text": text,
            "hex": self.to_hex(limit=max_hex_bytes, sep=" "),
            "base64": self.to_base64() if len(self.raw) <= 1_048_576 else "",
            "is_binary": is_bin,
            "byte_length": len(self.raw),
            "truncated": truncated,
        }


@dataclass(slots=True)
class OperationOutput:
    """Result returned by an operation handler."""

    payload: DataPayload
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ParamSpec:
    """Declarative parameter definition used by both validation and UI forms."""

    name: str
    label: str
    label_ru: str
    type: str = "text"  # text | textarea | number | select | boolean
    default: Any = ""
    options: list[dict[str, str]] | None = None
    placeholder: str = ""
    min: float | None = None
    max: float | None = None
    step: float | None = None
    help_text: str = ""
    help_text_ru: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "label_ru": self.label_ru,
            "type": self.type,
            "default": self.default,
            "options": self.options,
            "placeholder": self.placeholder,
            "min": self.min,
            "max": self.max,
            "step": self.step,
            "help_text": self.help_text,
            "help_text_ru": self.help_text_ru,
        }


OperationFn = Callable[[DataPayload, dict[str, Any]], OperationOutput]


@dataclass(slots=True)
class OperationSpec:
    """Self-describing operation contract shared across core, plugins, API, and UI."""

    id: str
    name: str
    name_ru: str
    category: OperationCategory
    description: str
    description_ru: str
    params: list[ParamSpec]
    fn: OperationFn
    reversible: bool = True
    tags: list[str] = field(default_factory=list)
    source: str = "builtin"

    def resolve_params(self, raw_params: dict[str, Any] | None) -> dict[str, Any]:
        provided = raw_params or {}
        resolved: dict[str, Any] = {}
        for spec in self.params:
            val = provided.get(spec.name, spec.default)
            if spec.type == "number":
                if val is None or val == "":
                    val = spec.default
                try:
                    if isinstance(spec.default, int) and not isinstance(spec.default, bool):
                        val = int(float(val))
                    else:
                        val = float(val)
                except (TypeError, ValueError) as exc:
                    raise OperationError(
                        f"Parameter '{spec.name}' must be a valid number.",
                        code="invalid_param",
                    ) from exc
                if spec.min is not None and val < spec.min:
                    val = type(spec.default)(spec.min) if isinstance(spec.default, int) else spec.min
                if spec.max is not None and val > spec.max:
                    val = type(spec.default)(spec.max) if isinstance(spec.default, int) else spec.max
            elif spec.type == "boolean":
                if isinstance(val, str):
                    val = val.strip().lower() in ("1", "true", "yes", "on")
                else:
                    val = bool(val)
            elif spec.type == "select":
                val = str(val if val is not None else spec.default)
                if spec.options:
                    allowed = {o["value"] for o in spec.options}
                    if val not in allowed:
                        val = str(spec.default)
            else:
                val = "" if val is None else str(val)
            resolved[spec.name] = val
        return resolved

    def to_metadata(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "name_ru": self.name_ru,
            "category": self.category.value,
            "description": self.description,
            "description_ru": self.description_ru,
            "params": [p.to_dict() for p in self.params],
            "reversible": self.reversible,
            "tags": self.tags,
            "source": self.source,
        }
