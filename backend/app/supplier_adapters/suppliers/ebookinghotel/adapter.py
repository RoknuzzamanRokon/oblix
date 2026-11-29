"""eBookingCenter (reseller API) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Availability only
for now; content waits for eBookingCenter's documentation. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         OAuth2 client-credentials tokens (Basic client auth), cached
    request.py      Bearer calls, one retry with a new token on 401, error mapping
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
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.ebookinghotel.auth import (
    PASSWORD,
    SEARCH_SCOPE,
    TOKENS,
    USERNAME,
)
from app.supplier_adapters.suppliers.ebookinghotel.operations import availability


@register
class EBookingAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="ebookinghotel",
        display_name="eBookingCenter",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(USERNAME, CredentialType.USERNAME, "eBookingCenter user name"),
            CredentialRequirement(PASSWORD, CredentialType.PASSWORD, "eBookingCenter password"),
        ),
        operations={SupplierOperation.AVAILABILITY: availability.SPEC},
        notes=(
            "Base URL https://www.ebookingcenter.com, host only (allowed host "
            "www.ebookingcenter.com). Content is not available yet."
        ),
    )

    async def op_availability(
        self, connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
    ) -> AdapterResult:
        return await availability.run(connection, payload, http)

    async def test_connection(self, connection: ResolvedConnection, http: SupplierHttp) -> str:
        """Asks for a new search token: proves the credentials and the scope without
        running a search."""
        await TOKENS.token(connection, http, SEARCH_SCOPE, fresh=True)
        return "eBookingCenter issued a token for hotel search."
