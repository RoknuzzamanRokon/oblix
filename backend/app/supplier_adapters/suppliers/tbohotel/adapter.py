"""TBO Holidays Hotel API supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    request.py      JSON POST, TBO error mapping (Status.Code)
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions

Authentication is HTTP Basic, OBLIX's built-in `basic` strategy, so there is no auth.py.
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
from app.supplier_adapters.suppliers.tbohotel.operations import availability, content
from app.supplier_adapters.suppliers.tbohotel.request import post

# TBO has no status call. The test asks for the details of hotel 1000000: Status 401
# (wrong credentials, or an IP TBO has not whitelisted) or 402 (blocked account) fails
# it; any other answer, even "not found", means TBO accepted the credentials and the IP.
CONNECTION_TEST_PAYLOAD = {"Hotelcodes": "1000000"}


@register
class TboHotelAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="tbohotel",
        display_name="TBO Holidays",
        auth_types=(AuthType.BASIC,),
        credentials=(
            CredentialRequirement("username", CredentialType.USERNAME, "TBO user name"),
            CredentialRequirement("password", CredentialType.PASSWORD, "TBO password"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://apiwr.tboholidays.com (allowed host apiwr.tboholidays.com). "
            "TBO answers only IP addresses it has whitelisted."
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
        url = connection.endpoint(SupplierOperation.CONTENT).url
        await post(http, url, content.DEFAULTS, dict(CONNECTION_TEST_PAYLOAD))
        return "TBO accepted the user name, password and this server's IP address."
