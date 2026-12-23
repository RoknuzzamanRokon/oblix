"""HyperGuest (direct API) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    request.py      the Bearer token, HyperGuest's error answers
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions

The slug is hyperguestdirect, the name formatting_api and s_hyperguestdirect_master
already use: HyperGuest's own API, not reached through an aggregator. Search and static
data are on two hosts; the same token works on both, and neither whitelists IP addresses
(calls from an address HyperGuest was never told about worked, 2026-12-23).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract, AuthType, CredentialRequirement
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.hyperguestdirect.operations import availability, content
from app.supplier_adapters.suppliers.hyperguestdirect.request import TOKEN, call

# The connection test searches a hotel id HyperGuest does not have: the answer is
# {"results": []} (53 bytes) with a good token, HTTP 401 with a wrong one.
TEST_HOTEL_ID = "999999999"
TEST_DAYS_AHEAD = 30


def connection_test_params(today: datetime | None = None) -> dict[str, Any]:
    day = (today or datetime.now(UTC)) + timedelta(days=TEST_DAYS_AHEAD)
    return {
        "checkIn": day.strftime("%Y-%m-%d"),
        "nights": 1,
        "guests": "1",
        "hotelIds": TEST_HOTEL_ID,
    }


@register
class HyperGuestDirectAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="hyperguestdirect",
        display_name="HyperGuest (direct)",
        auth_types=(AuthType.CUSTOM,),
        credentials=(CredentialRequirement(TOKEN, CredentialType.TOKEN, "HyperGuest token"),),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://search-api.hyperguest.io; content comes from "
            "https://hg-static.hyperguest.com. Allowed hosts: search-api.hyperguest.io, "
            "hg-static.hyperguest.com. Availability: clients send HyperGuest's search "
            'parameters as JSON, {"checkIn": "2027-05-13", "nights": 1, "guests": "2", '
            '"customerNationality": "IQ", "hotelIds": "78784,72786"}, at most 250 hotels '
            '(14 MB, about 18 s): use a 60 s timeout. Content: {"hotelId": "72786"}.'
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
        endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
        await call(connection, http, endpoint.http_method, endpoint.url, connection_test_params())
        return "HyperGuest accepted the token."
