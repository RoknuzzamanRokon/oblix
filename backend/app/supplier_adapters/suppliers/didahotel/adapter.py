"""DidaTravel supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the rate API's body Header and the static API's Basic auth
    request.py      calls to both APIs, Dida error mapping
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions
"""

from __future__ import annotations

import datetime
from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract, AuthType, CredentialRequirement
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.didahotel.auth import (
    CLIENT_ID,
    LICENSE_KEY,
    STATIC_PASSWORD,
    STATIC_USERNAME,
)
from app.supplier_adapters.suppliers.didahotel.operations import availability, content
from app.supplier_adapters.suppliers.didahotel.request import rate_call, static_call


def connection_test_search(today: datetime.date) -> dict[str, Any]:
    """A search for hotel id 1, 30 days ahead. Dida checks the ClientID and LicenseKey
    first: only 2017 (or an HTTP error) fails the test, "no room" does not."""
    start = today + datetime.timedelta(days=30)
    return {
        "HotelIDList": ["1"],
        "CheckInDate": start.isoformat(),
        "CheckOutDate": (start + datetime.timedelta(days=1)).isoformat(),
        "IsRealTime": {"Value": True, "RoomCount": 1},
        "RealTimeOccupancy": {"AdultCount": 1, "ChildCount": 0, "ChildAgeDetails": []},
        "Currency": "USD",
        "Nationality": "SA",
    }


@register
class DidaAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="didahotel",
        display_name="DidaTravel",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(CLIENT_ID, CredentialType.CLIENT_ID, "Rate API ClientID"),
            CredentialRequirement(LICENSE_KEY, CredentialType.API_KEY, "Rate API LicenseKey"),
            CredentialRequirement(
                STATIC_USERNAME, CredentialType.USERNAME, "Static content API username"
            ),
            CredentialRequirement(
                STATIC_PASSWORD, CredentialType.PASSWORD, "Static content API password"
            ),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://apiint.didatravel.com (searches); content goes to "
            "https://static-apiint.didatravel.com. Allowed hosts: apiint.didatravel.com, "
            "static-apiint.didatravel.com. Clients send Dida's JSON without Header."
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
        """Both APIs, because each has its own credentials."""
        today = datetime.datetime.now(datetime.UTC).date()
        search_url = connection.endpoint(SupplierOperation.AVAILABILITY).url
        await rate_call(connection, http, search_url, connection_test_search(today))
        content_url = connection.endpoint(SupplierOperation.CONTENT).url
        await static_call(connection, http, content_url, content.DEFAULTS, {"hotelIds": [1]})
        return "DidaTravel accepted the rate API and the static content API credentials."
