"""Oryx (TassPro, Global Innovations) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    request.py      the ApiKey header, TassPro's two error shapes
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions

TassPro lets in only whitelisted IP addresses, and from any other address the connection
times out. apiv2.giinfotech.ae has an IPv4 address only, so the connection needs no
IPv4-only setting.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract, AuthType, CredentialRequirement
from app.supplier_adapters.base.exceptions import SupplierTimeoutError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.oryxhotel.operations import availability, content
from app.supplier_adapters.suppliers.oryxhotel.request import API_KEY, call

# The connection test asks HotelInfo for one hotel (Jumeirah Beach Hotel): a small answer
# that proves the key and that this server's IP address is let in.
CONNECTION_TEST_PAYLOAD = {"hotelCode": "4999"}


@register
class OryxAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="oryxhotel",
        display_name="Oryx (TassPro)",
        auth_types=(AuthType.CUSTOM,),
        credentials=(CredentialRequirement(API_KEY, CredentialType.API_KEY, "TassPro API key"),),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://apiv2.giinfotech.ae (allowed host apiv2.giinfotech.ae). "
            "Global Innovations must whitelist the OBLIX server's IP address: from any "
            "other address calls time out. Availability: clients send TassPro's Search "
            'body {"SearchParameter": {...}} with one HotelCode; OBLIX then asks '
            "RoomDetails for the hotel found and returns its rooms (two supplier calls, "
            'each with the connection\'s timeout). Content: {"hotelCode": "..."}.'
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
        try:
            await call(connection, http, url, CONNECTION_TEST_PAYLOAD)
        except SupplierTimeoutError as exc:
            raise SupplierTimeoutError(
                "TassPro did not answer. It lets in only whitelisted IP addresses: check "
                "that Global Innovations has whitelisted this server's IP address."
            ) from exc
        return "TassPro accepted the API key from this server's IP address."
