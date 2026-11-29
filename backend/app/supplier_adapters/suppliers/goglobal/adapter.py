"""GoGlobal (XML web service, SOAP 1.2) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the credential <Header> inside every request
    request.py      SOAP envelope, JSON <-> XML, GoGlobal error mapping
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
from app.supplier_adapters.suppliers.goglobal.auth import AGENCY, PASSWORD, USERNAME
from app.supplier_adapters.suppliers.goglobal.operations import availability, content
from app.supplier_adapters.suppliers.goglobal.request import call

# GoGlobal has no status call. The test asks for the info of hotel 1: wrong credentials
# give error 104 (an OBLIX auth failure); any other answer, even "not found", means the
# credentials were accepted.
CONNECTION_TEST_PAYLOAD = {"Main": {"InfoHotelId": 1, "InfoLanguage": "en"}}


@register
class GoGlobalAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="goglobal",
        display_name="GoGlobal",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(AGENCY, CredentialType.OTHER, "GoGlobal agency ID"),
            CredentialRequirement(USERNAME, CredentialType.USERNAME, "GoGlobal user"),
            CredentialRequirement(PASSWORD, CredentialType.PASSWORD, "GoGlobal password"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://innovatesolution.xml.goglobal.travel (allowed host "
            "innovatesolution.xml.goglobal.travel). Clients send the <Main> element as "
            'JSON: {"Main": {...}}.'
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
        await call(connection, http, url, content.OPERATION, CONNECTION_TEST_PAYLOAD)
        return "GoGlobal accepted the agency, user name and password."
