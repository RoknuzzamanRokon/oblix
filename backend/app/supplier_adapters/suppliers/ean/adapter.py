"""EAN (Expedia Rapid API v3) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the signed "EAN APIKey=...,Signature=...,timestamp=..." header
    request.py      signed GETs, query parameters, Rapid error mapping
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
from app.supplier_adapters.suppliers.ean.auth import API_KEY, SECRET
from app.supplier_adapters.suppliers.ean.operations import availability, content
from app.supplier_adapters.suppliers.ean.request import check, send

# Rapid has no status call. The test asks for the content of property 1: a 401 or 403
# fails it; any other answer from Rapid (content, {} or 404) means the key and signature
# were accepted.
CONNECTION_TEST_PARAMS = {**content.DEFAULTS, "property_id": "1"}


@register
class EanAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="ean",
        display_name="EAN (Expedia Rapid)",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(API_KEY, CredentialType.API_KEY, "Rapid API key"),
            CredentialRequirement(SECRET, CredentialType.SECRET, "Rapid shared secret"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://api.ean.com (production) or https://test.ean.com (Rapid test "
            "environment); allowed hosts api.ean.com, test.ean.com."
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
        response = await send(connection, http, url, dict(CONNECTION_TEST_PARAMS))
        if response.status_code != 404:  # 404: no property 1, but the key was accepted
            check(response)
        return "EAN accepted the API key and signature."
