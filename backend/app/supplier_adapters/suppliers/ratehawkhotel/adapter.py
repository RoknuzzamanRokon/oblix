"""RateHawk (Emerging Travel Group B2B API v3) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    request.py      JSON calls and RateHawk error mapping (auth is OBLIX's `basic`)
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract, AuthType, CredentialRequirement
from app.supplier_adapters.base.exceptions import SupplierApiError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.ratehawkhotel.operations import availability, content
from app.supplier_adapters.suppliers.ratehawkhotel.request import get_json

# Lists the endpoints this key may use, so the test also shows whether one key covers
# both operations.
OVERVIEW_PATH = "/api/b2b/v3/overview/"
_NEEDED = {"search": availability.PATH, "hotel info": content.PATH}


def _inactive(overview: Any) -> list[str] | None:
    """Names of needed endpoints the key may not use; None if the answer has an unknown
    shape (then the credentials were accepted and that is all the test can say)."""
    entries = overview.get("data") if isinstance(overview, dict) else None
    if not isinstance(entries, list):
        return None
    active = {
        str(e.get("endpoint", "")).strip("/")
        for e in entries
        if isinstance(e, dict) and e.get("is_active")
    }
    known = {str(e.get("endpoint", "")).strip("/") for e in entries if isinstance(e, dict)}
    if not known:
        return None
    return [name for name, path in _NEEDED.items() if path.strip("/") not in active]


@register
class RateHawkAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="ratehawkhotel",
        display_name="RateHawk",
        auth_types=(AuthType.BASIC,),
        credentials=(
            CredentialRequirement("username", CredentialType.USERNAME, "RateHawk key ID"),
            CredentialRequirement("password", CredentialType.PASSWORD, "RateHawk API key"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://api.worldota.net (allowed host api.worldota.net); "
            "api.ratehawk.com serves the same API. Search limit: 150 requests a minute."
        ),
    )

    async def op_availability(
        self, connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
    ) -> AdapterResult:
        return await availability.run(connection, payload, http)

    async def op_content(
        self, connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
    ) -> AdapterResult:
        return await content.run(connection, payload, http)

    async def test_connection(self, connection: ResolvedConnection, http: SupplierHttp) -> str:
        overview = await get_json(http, connection.base_url.rstrip("/") + OVERVIEW_PATH)
        inactive = _inactive(overview)
        if inactive:
            raise SupplierApiError(
                f"RateHawk accepted the key, but it may not use: {', '.join(inactive)}."
            )
        if inactive is None:
            return "RateHawk accepted the key ID and API key."
        return "RateHawk accepted the key; search and hotel info are both enabled."
