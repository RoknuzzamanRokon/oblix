"""Test doubles for adapter tests."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.secret_bag import SecretBag
from app.supplier_adapters.base.connection import EndpointConfig, ResolvedConnection


class FakeHttp:
    """Records calls and replays queued responses."""

    def __init__(self, responses: list[httpx.Response] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self.responses = list(responses or [])

    async def request(self, method: str, url: str, **kwargs: Any) -> httpx.Response:
        self.calls.append({"method": method, "url": url, **kwargs})
        if self.responses:
            return self.responses.pop(0)
        return httpx.Response(200, json={"ok": True})


def connection(
    *,
    secrets: dict[str, str] | None = None,
    auth_type: str = "none",
    auth_config: dict[str, Any] | None = None,
    profile_id: int = 1,
    endpoints: dict[str, EndpointConfig] | None = None,
) -> ResolvedConnection:
    return ResolvedConnection(
        client_id=1,
        client_code="XCLIENT",
        profile_id=profile_id,
        profile_code="MAIN",
        supplier_slug="test",
        environment="sandbox",
        base_url="https://api.test.example",
        allowed_hosts=("api.test.example",),
        endpoints=endpoints
        or {
            "availability": EndpointConfig(
                "availability", "https://api.test.example/avail", "POST", "application/json"
            )
        },
        auth_type=auth_type,
        auth_config=auth_config or {},
        secrets=SecretBag(secrets or {}),
        timeout_seconds=5,
        retry_limit=0,
    )


# --- a test adapter used by configuration / resolver tests ---------------------------

from app.core.operations import SupplierOperation  # noqa: E402
from app.db.enums import CredentialType  # noqa: E402
from app.supplier_adapters.base.adapter import SupplierAdapter  # noqa: E402
from app.supplier_adapters.base.contract import (  # noqa: E402
    AdapterContract,
    AuthType,
    CredentialRequirement,
    OperationSpec,
)


class AcmeAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="acme",
        display_name="Acme Hotels (test)",
        auth_types=(AuthType.BASIC, AuthType.API_KEY, AuthType.OAUTH2_CLIENT_CREDENTIALS),
        credentials=(CredentialRequirement("agency_code", CredentialType.OTHER, "Agency code"),),
        operations={
            SupplierOperation.AVAILABILITY: OperationSpec("/v1/availability"),
            SupplierOperation.SEARCH: OperationSpec("/v1/search", http_method="GET"),
            SupplierOperation.BOOKING: OperationSpec("/v1/bookings"),
        },
        auth_config_keys=("agency_header",),
    )
