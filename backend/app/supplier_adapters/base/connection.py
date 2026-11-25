"""The resolved, client-specific connection handed to an adapter.

An adapter receives exactly one ResolvedConnection and must never look up other
clients, profiles or credentials itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.operations import SupplierOperation
from app.core.secret_bag import SecretBag


@dataclass(frozen=True)
class EndpointConfig:
    key: str
    url: str
    http_method: str
    content_type: str
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ResolvedConnection:
    client_id: int
    client_code: str
    profile_id: int
    profile_code: str
    supplier_slug: str
    environment: str
    base_url: str
    allowed_hosts: tuple[str, ...]
    endpoints: dict[str, EndpointConfig]
    auth_type: str
    auth_config: dict[str, Any]
    secrets: SecretBag = field(repr=False)
    timeout_seconds: int = 30
    retry_limit: int = 0

    def endpoint(self, operation: SupplierOperation | str) -> EndpointConfig:
        from app.core.errors import ErrorCode, OblixError

        key = str(operation)
        if key not in self.endpoints:
            raise OblixError(
                ErrorCode.ENDPOINT_CONFIGURATION_ERROR,
                f"No endpoint is configured for operation '{key}'.",
            )
        return self.endpoints[key]

    def __repr__(self) -> str:
        return (
            f"ResolvedConnection(client={self.client_code!r}, profile={self.profile_code!r}, "
            f"supplier={self.supplier_slug!r}, env={self.environment!r}, secrets=***)"
        )
