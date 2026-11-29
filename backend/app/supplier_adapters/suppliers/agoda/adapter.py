"""Agoda (affiliate) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract and routing (this file)
    auth.py         site ID + API key: Authorization header or feed query parameters
    request.py      Lite API (JSON) and content feed (XML) calls, Agoda error mapping
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract, AuthType, CredentialRequirement
from app.supplier_adapters.base.exceptions import SupplierApiError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.agoda.auth import API_KEY, SITE_ID
from app.supplier_adapters.suppliers.agoda.operations import availability, content
from app.supplier_adapters.suppliers.agoda.request import check_api_response, send_api

# Agoda has no status call. The connection test asks for one night at one property a
# month ahead: any answer other than 401/403 or a server error means the site ID and API
# key were accepted, even if Agoda finds nothing to sell.
CONNECTION_TEST_PROPERTY = 1
CONNECTION_TEST_WAIT_SECONDS = 5


def _connection_test_body() -> dict[str, Any]:
    check_in = datetime.now(UTC).date() + timedelta(days=30)
    return {
        "waitTime": CONNECTION_TEST_WAIT_SECONDS,
        "criteria": {
            "propertyIds": [CONNECTION_TEST_PROPERTY],
            "checkIn": check_in.isoformat(),
            "checkOut": (check_in + timedelta(days=1)).isoformat(),
            "rooms": 1,
            "adults": 1,
            "children": 0,
            "language": "en-us",
            "currency": "USD",
        },
    }


@register
class AgodaAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="agoda",
        display_name="Agoda",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(SITE_ID, CredentialType.OTHER, "Agoda affiliate site ID"),
            CredentialRequirement(API_KEY, CredentialType.API_KEY, "Agoda affiliate API key"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://affiliateapi7643.agoda.com (availability). Content comes from "
            "https://affiliatefeed.agoda.com. Allowed hosts: affiliateapi7643.agoda.com and "
            "affiliatefeed.agoda.com."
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
        url = connection.endpoint(SupplierOperation.AVAILABILITY).url
        response = await send_api(connection, http, url, _connection_test_body(), idempotent=True)
        if response.status_code >= 500:
            raise SupplierApiError(supplier_status=response.status_code)
        if response.status_code in (401, 403, 429):
            check_api_response(response)
        return "Agoda accepted the site ID and API key."
