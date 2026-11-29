"""Builds the effective endpoint map for a profile: adapter defaults + profile overrides,
every URL validated against the supplier's allowed hosts."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings
from app.core.errors import ErrorCode, OblixError
from app.core.url_safety import UnsafeUrlError, validate_base_url
from app.db.models.connection_config import SupplierEndpointConfig
from app.db.models.profile import SupplierApiProfile
from app.supplier_adapters.base.connection import EndpointConfig
from app.supplier_adapters.base.contract import AdapterContract

_PATH_RE = re.compile(r"^/?[A-Za-z0-9._~!$&'()*+,;=:@%/{}-]*$")


def validate_path(path: str) -> str:
    value = path.strip()
    if "://" in value or value.startswith("//") or "\\" in value:
        raise UnsafeUrlError("Endpoint path must be relative (no scheme or host).")
    if any(seg == ".." for seg in value.split("/")):
        raise UnsafeUrlError("Endpoint path must not contain '..'.")
    if "?" in value or "#" in value or not _PATH_RE.match(value):
        raise UnsafeUrlError("Endpoint path contains invalid characters.")
    return value


def join_url(base: str, path: str) -> str:
    if not path:
        return base
    return f"{base.rstrip('/')}/{path.lstrip('/')}"


@dataclass(frozen=True)
class EffectiveEndpoint:
    endpoint: EndpointConfig
    source: str  # "adapter" | "override"


def allowed_hosts_of(profile: SupplierApiProfile) -> list[str]:
    return [h.host for h in profile.supplier.allowed_hosts]


def check_base_url(url: str, profile: SupplierApiProfile) -> str:
    allow_loopback = not get_settings().is_production
    return validate_base_url(url, allowed_hosts_of(profile), allow_loopback=allow_loopback)


def build_endpoints(
    profile: SupplierApiProfile,
    contract: AdapterContract,
    overrides: Sequence[SupplierEndpointConfig],
) -> dict[str, EffectiveEndpoint]:
    """Raise ENDPOINT_CONFIGURATION_ERROR if a URL cannot be built safely."""
    by_key = {o.endpoint_key: o for o in overrides}
    keys: list[str] = [op.value for op in contract.operations] + [
        k for k in by_key if k not in {op.value for op in contract.operations}
    ]
    result: dict[str, EffectiveEndpoint] = {}
    for key in keys:
        override = by_key.get(key)
        spec = next((s for op, s in contract.operations.items() if op.value == key), None)
        # An override wins, then the adapter's own host for this operation, then the
        # connection's base URL.
        base = (
            (override.base_url if override else None)
            or (spec.default_base_url if spec else None)
            or profile.base_url
        )
        path = override.path if override and override.path is not None else None
        if path is None:
            path = spec.default_path if spec else ""
        method = (override.http_method if override else None) or (
            spec.http_method if spec else "POST"
        )
        content_type = (override.content_type if override else None) or (
            spec.content_type if spec else "application/json"
        )
        extra: dict[str, Any] = dict(override.extra_config or {}) if override else {}
        if not base:
            raise OblixError(
                ErrorCode.ENDPOINT_CONFIGURATION_ERROR,
                "The supplier connection has no base URL configured.",
            )
        try:
            safe_base = check_base_url(base, profile)
            url = join_url(safe_base, validate_path(path))
        except UnsafeUrlError as exc:
            raise OblixError(
                ErrorCode.ENDPOINT_CONFIGURATION_ERROR,
                f"Endpoint '{key}' is not allowed: {exc}",
            ) from exc
        result[key] = EffectiveEndpoint(
            EndpointConfig(
                key=key, url=url, http_method=method.upper(), content_type=content_type, extra=extra
            ),
            "override" if override else "adapter",
        )
    return result
