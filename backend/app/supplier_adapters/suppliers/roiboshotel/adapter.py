"""Roibos (Juniper web service) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the <Login> inside every request
    request.py      SOAP envelope from the client's JSON, Juniper error mapping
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
from app.supplier_adapters.suppliers.roiboshotel.auth import EMAIL, PASSWORD
from app.supplier_adapters.suppliers.roiboshotel.operations import availability, content
from app.supplier_adapters.suppliers.roiboshotel.request import call

# Juniper has no status call. The test asks the content of one hotel code: a wrong login
# fails it (INVALID_USER_OR_PASSWORD); any other answer, even "not found", means the
# login was accepted.
CONNECTION_TEST_PAYLOAD = {"HotelContentRQ": {"HotelContentList": {"Hotel": {"@Code": "0"}}}}


@register
class RoibosAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="roiboshotel",
        display_name="Roibos (Juniper)",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(EMAIL, CredentialType.USERNAME, "Roibos login email"),
            CredentialRequirement(PASSWORD, CredentialType.PASSWORD, "Roibos password"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://juniper-xmlcredit.roibos.com, host only (allowed host "
            "juniper-xmlcredit.roibos.com). Clients send the Juniper request element as "
            'JSON without Login: {"HotelAvailRQ": {...}} / {"HotelContentRQ": {...}}.'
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
        await call(connection, http, url, content.METHOD, dict(CONNECTION_TEST_PAYLOAD))
        return "Roibos accepted the email and password."
