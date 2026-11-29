"""Tourmind (TMS API 2.0) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         RequestHeader in the body, X-Agent-Code / X-Username headers
    request.py      the one POST every operation uses, Tourmind error mapping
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
from app.supplier_adapters.suppliers.tourmindhotel.auth import AGENT_CODE, PASSWORD, USERNAME
from app.supplier_adapters.suppliers.tourmindhotel.operations import availability, content
from app.supplier_adapters.suppliers.tourmindhotel.request import post

# Tourmind has no status call. The test asks for one hotel of the static list: small,
# and it fails with error 105 when the credentials are wrong.
CONNECTION_TEST_BODY = {
    "CountryCode": "AE",
    "Lang": "en-US",
    "Pagination": {"PageIndex": 1, "PageSize": 1},
}


@register
class TourmindAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="tourmindhotel",
        display_name="Tourmind",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(AGENT_CODE, CredentialType.OTHER, "Tourmind agent code"),
            CredentialRequirement(USERNAME, CredentialType.USERNAME, "Tourmind user name"),
            CredentialRequirement(PASSWORD, CredentialType.PASSWORD, "Tourmind password"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://tmsapi.tourmind.cn (allowed host tmsapi.tourmind.cn). "
            "Tourmind's public test account is tms_test / tms_test / tms_test."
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
        await post(connection, http, url, dict(CONNECTION_TEST_BODY))
        return "Tourmind accepted the agent code, user name and password."
