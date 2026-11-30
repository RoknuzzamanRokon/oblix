"""Paximum (SAN TSG TourVisio API) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         login tokens (2 hours, kept 90 minutes), cached per connection
    request.py      Bearer calls, one retry with a new token on TokenRequired / 401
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
from app.supplier_adapters.suppliers.paximumhotel.auth import AGENCY, PASSWORD, TOKENS, USER
from app.supplier_adapters.suppliers.paximumhotel.operations import availability, content


@register
class PaximumAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="paximumhotel",
        display_name="Paximum",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(AGENCY, CredentialType.OTHER, "Paximum agency code"),
            CredentialRequirement(USER, CredentialType.USERNAME, "Paximum user"),
            CredentialRequirement(PASSWORD, CredentialType.PASSWORD, "Paximum password"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://service.paximum.com, host only (allowed host "
            "service.paximum.com). Clients send Paximum's JSON body; OBLIX logs in and "
            "adds the token."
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
        """Logs in afresh: proves the agency, user and password without a search."""
        await TOKENS.token(connection, http, fresh=True)
        return "Paximum accepted the agency, user and password and issued a token."
