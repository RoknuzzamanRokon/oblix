"""Adapter registry keyed by supplier slug."""

from __future__ import annotations

import importlib

from app.supplier_adapters.base.adapter import SupplierAdapter
from app.supplier_adapters.base.contract import AdapterContract

_REGISTRY: dict[str, type[SupplierAdapter]] = {}

# Built-in adapter modules, loaded in every environment. Add one line per supplier, in the
# same change that adds its adapter, once it has been checked against the supplier's docs.
BUILTIN_MODULES: tuple[str, ...] = (
    "app.supplier_adapters.suppliers.hotelbeds.adapter",
    "app.supplier_adapters.suppliers.agoda.adapter",
    "app.supplier_adapters.suppliers.ratehawkhotel.adapter",
    "app.supplier_adapters.suppliers.tourmindhotel.adapter",
    "app.supplier_adapters.suppliers.ebookinghotel.adapter",
    "app.supplier_adapters.suppliers.goglobal.adapter",
    "app.supplier_adapters.suppliers.ean.adapter",
    "app.supplier_adapters.suppliers.restel.adapter",
    "app.supplier_adapters.suppliers.mgholiday.adapter",
    "app.supplier_adapters.suppliers.tbohotel.adapter",
    "app.supplier_adapters.suppliers.stuba_tgx.adapter",
    "app.supplier_adapters.suppliers.paximumhotel.adapter",
    "app.supplier_adapters.suppliers.travelrobothotel.adapter",
    "app.supplier_adapters.suppliers.roiboshotel.adapter",
    "app.supplier_adapters.suppliers.dotw.adapter",
    "app.supplier_adapters.suppliers.didahotel.adapter",
    "app.supplier_adapters.suppliers.elonghotel.adapter",
)

# Registered only outside production.
DEVELOPMENT_MODULES: tuple[str, ...] = ("app.supplier_adapters.suppliers.mock.adapter",)


def register[T: type[SupplierAdapter]](cls: T) -> T:
    """Slugs are matched ignoring case: the registry is keyed by the slug in lower case."""
    slug = cls.contract.slug
    existing = _REGISTRY.get(slug.lower())
    if existing is not None and existing is not cls:
        raise RuntimeError(f"Adapter for slug {slug!r} is already registered.")
    _REGISTRY[slug.lower()] = cls
    return cls


def unregister(slug: str) -> None:
    _REGISTRY.pop(slug.lower(), None)


def load_builtin_adapters(*, include_development: bool = True) -> None:
    modules = BUILTIN_MODULES + (DEVELOPMENT_MODULES if include_development else ())
    for module in modules:
        mod = importlib.import_module(module)
        # Re-register in case a test unregistered the slug after the first import.
        for value in vars(mod).values():
            if (
                isinstance(value, type)
                and issubclass(value, SupplierAdapter)
                and value is not SupplierAdapter
                and value.__module__ == mod.__name__
            ):
                register(value)


def get_adapter(slug: str) -> SupplierAdapter | None:
    cls = _REGISTRY.get(slug.lower())
    return cls() if cls else None


def get_contract(slug: str) -> AdapterContract | None:
    cls = _REGISTRY.get(slug.lower())
    return cls.contract if cls else None


def all_contracts() -> list[AdapterContract]:
    return [cls.contract for _, cls in sorted(_REGISTRY.items())]
