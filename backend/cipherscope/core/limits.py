"""Safety and resource limits for CipherScope execution."""

from __future__ import annotations

from cipherscope.core.types import OperationError

MAX_INPUT_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB for file/stego inspection
MAX_PIPELINE_STEPS = 50
DEFAULT_MAGIC_TIMEOUT_MS = 3500
MAX_MAGIC_TIMEOUT_MS = 15000
MAX_STRINGS_COUNT = 1000
MAX_HEX_DUMP_BYTES = 65536


def check_input_size(data: bytes, limit: int = MAX_INPUT_BYTES, label: str = "Input") -> None:
    if len(data) > limit:
        raise OperationError(
            f"{label} size ({len(data):,} bytes) exceeds safety limit ({limit:,} bytes).",
            code="size_limit",
        )


def check_pipeline_length(count: int) -> None:
    if count > MAX_PIPELINE_STEPS:
        raise OperationError(
            f"Pipeline step count ({count}) exceeds limit ({MAX_PIPELINE_STEPS}).",
            code="step_limit",
        )
