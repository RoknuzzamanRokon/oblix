"""Travelrobot (Booking Agora API) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         tokens (120 minutes, kept 90), cached per connection; IP refusals
    request.py      the token inside the body, one retry on GE0002, error mapping
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions

Travelrobot lets in only whitelisted IP addresses, and the whitelisted address is an
IPv4 one: the contract asks OBLIX to connect over IPv4 only.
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
from app.supplier_adapters.suppliers.travelrobothotel.auth import (
    CHANNEL_CODE,
    CHANNEL_PASSWORD,
    TOKENS,
)
from app.supplier_adapters.suppliers.travelrobothotel.operations import availability, content


@register
class TravelrobotAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="travelrobothotel",
        display_name="Travelrobot (Booking Agora)",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(CHANNEL_CODE, CredentialType.USERNAME, "Channel code"),
            CredentialRequirement(CHANNEL_PASSWORD, CredentialType.PASSWORD, "Channel password"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://api.bookingagora.com, host only (allowed host "
            "api.bookingagora.com). Travelrobot must whitelist the OBLIX server's IPv4 "
            "address. Searches take 11-20 s: set the connection timeout to 90 s. Clients "
            'send {"filter": {...}} / {"request": {...}} without the token.'
        ),
        ipv4_only=True,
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
        """Asks for a new token: proves the channel code, the password and that this
        server's IP address is let in, without a search."""
        await TOKENS.token(connection, http, fresh=True)
        return "Travelrobot accepted the channel code and password and issued a token."
