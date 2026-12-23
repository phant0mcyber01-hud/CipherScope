"""Central operation registry used by encoders, ciphers, Liber Primus, and plugins."""

from __future__ import annotations

from collections import OrderedDict
from typing import Any

from cipherscope.core.types import OperationCategory, OperationError, OperationSpec


class OperationRegistry:
    def __init__(self) -> None:
        self._ops: OrderedDict[str, OperationSpec] = OrderedDict()
        self._initialized: bool = False
        self.plugin_report: dict[str, Any] = {"loaded": [], "failed": []}

    def register(self, spec: OperationSpec) -> None:
        self._ops[spec.id] = spec

    def register_many(self, specs: list[OperationSpec]) -> None:
        for spec in specs:
            self.register(spec)

    def get(self, op_id: str) -> OperationSpec:
        spec = self._ops.get(op_id)
        if spec is None:
            raise OperationError(f"Unknown operation: '{op_id}'.", code="unknown_operation")
        return spec

    def has(self, op_id: str) -> bool:
        return op_id in self._ops

    def list_all(self) -> list[OperationSpec]:
        return list(self._ops.values())

    def list_by_category(self, category: OperationCategory) -> list[OperationSpec]:
        return [op for op in self._ops.values() if op.category == category]

    def clear_plugins(self) -> None:
        to_delete = [op_id for op_id, op in self._ops.items() if op.source == "plugin"]
        for op_id in to_delete:
            del self._ops[op_id]

    def to_metadata_list(self) -> list[dict[str, Any]]:
        return [op.to_metadata() for op in self._ops.values()]


registry = OperationRegistry()


def initialize_registry(force_reload_plugins: bool = False) -> OperationRegistry:
    """Populate the global registry with all built-in modules and plugins."""
    if not registry._initialized:
        from cipherscope.ciphers.advanced import get_advanced_cipher_operations
        from cipherscope.ciphers.classic import get_classic_cipher_operations
        from cipherscope.ciphers.modern import get_modern_crypto_operations
        from cipherscope.encoders.builtin import get_encoder_operations
        from cipherscope.modules.liber_primus.operations import get_liber_primus_operations

        registry.register_many(get_encoder_operations())
        registry.register_many(get_classic_cipher_operations())
        registry.register_many(get_advanced_cipher_operations())
        registry.register_many(get_modern_crypto_operations())
        registry.register_many(get_liber_primus_operations())
        registry._initialized = True

        from cipherscope.plugins.loader import load_plugins

        registry.plugin_report = load_plugins(registry)
    elif force_reload_plugins:
        from cipherscope.plugins.loader import load_plugins

        registry.clear_plugins()
        registry.plugin_report = load_plugins(registry)

    return registry
