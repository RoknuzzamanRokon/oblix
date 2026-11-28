"""Hotelbeds (APItude) supplier adapter.

DRAFT: not listed in BUILTIN_MODULES yet, so the running app does not load it. It goes
live once docs/README.md is filled in and the code is checked against the Hotelbeds
sandbox.

    adapter.py      contract and routing (this file)
    auth.py         Api-key / X-Signature headers
    request.py      signed JSON request shared by every operation
    operations/     one module per OBLIX operation
    docs/           Hotelbeds documentation links and the facts this code relies on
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
from app.supplier_adapters.suppliers.hotelbeds.auth import API_KEY, SECRET
from app.supplier_adapters.suppliers.hotelbeds.operations import availability, content
from app.supplier_adapters.suppliers.hotelbeds.request import send

# Cheap authenticated call for the dashboard connection test. DRAFT: confirm in docs.
STATUS_PATH = "/hotel-api/1.0/status"


@register
class HotelbedsAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="hotelbeds",
        display_name="Hotelbeds",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(API_KEY, CredentialType.API_KEY, "Sent as the Api-key header"),
            CredentialRequirement(
                SECRET, CredentialType.SECRET, "Only used to sign requests; never sent"
            ),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://api.test.hotelbeds.com (sandbox) or https://api.hotelbeds.com "
            "(production); add the same host to the supplier's allowed hosts."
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
        url = connection.base_url.rstrip("/") + STATUS_PATH
        await send(connection, http, "GET", url, idempotent=True)
        return "Hotelbeds accepted the API key and signature."
