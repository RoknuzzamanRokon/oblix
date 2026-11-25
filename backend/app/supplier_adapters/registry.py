"""Adapter registry keyed by supplier slug."""

from __future__ import annotations

import importlib

from app.supplier_adapters.base.adapter import SupplierAdapter
from app.supplier_adapters.base.contract import AdapterContract

_REGISTRY: dict[str, type[SupplierAdapter]] = {}

# Built-in adapter modules. Add one line per supplier.
BUILTIN_MODULES: tuple[str, ...] = ()


def register[T: type[SupplierAdapter]](cls: T) -> T:
    slug = cls.contract.slug
    existing = _REGISTRY.get(slug)
    if existing is not None and existing is not cls:
        raise RuntimeError(f"Adapter for slug {slug!r} is already registered.")
    _REGISTRY[slug] = cls
    return cls


def unregister(slug: str) -> None:
    _REGISTRY.pop(slug, None)


def load_builtin_adapters() -> None:
    for module in BUILTIN_MODULES:
        importlib.import_module(module)


def get_adapter(slug: str) -> SupplierAdapter | None:
    cls = _REGISTRY.get(slug)
    return cls() if cls else None


def get_contract(slug: str) -> AdapterContract | None:
    cls = _REGISTRY.get(slug)
    return cls.contract if cls else None


def all_contracts() -> list[AdapterContract]:
    return [cls.contract for _, cls in sorted(_REGISTRY.items())]
