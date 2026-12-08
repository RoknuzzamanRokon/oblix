"""eLong (Tongcheng-eLong open platform) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the per-call md5 signature (no token)
    request.py      the `data` parameter, the signed GET, eLong's error mapping
    operations/     one module per OBLIX operation
    docs/           where each fact comes from, limits, open questions

eLong lets in only whitelisted IP addresses. api.elong.com has IPv4 addresses only, so
the connection needs no IPv4-only setting.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract, AuthType, CredentialRequirement
from app.supplier_adapters.base.exceptions import SupplierApiError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.elonghotel.auth import APP_KEY, SECRET, USER
from app.supplier_adapters.suppliers.elonghotel.operations import availability, content
from app.supplier_adapters.suppliers.elonghotel.request import SUCCESS, Method, call, error

# The connection test asks for one city: a small answer that proves the user, the app
# key, the secret and that this server's IP address is let in.
CONNECTION_TEST = Method("hotel.static.city")
CONNECTION_TEST_PAYLOAD = {"Request": {"PageIndex": 1, "PageSize": 1}}


@register
class ElongAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="elonghotel",
        display_name="eLong",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(USER, CredentialType.USERNAME, "User (account name)"),
            CredentialRequirement(APP_KEY, CredentialType.API_KEY, "App key"),
            CredentialRequirement(SECRET, CredentialType.SECRET, "Secret key"),
        ),
        auth_settings=(availability.SEARCH_METHOD_SETTING,),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://api.elong.com (production) or https://api-test.elong.com "
            "(test, users start with Agent); allowed hosts api.elong.com, "
            "api-test.elong.com. eLong must whitelist the OBLIX server's IP address. "
            'Clients send {"Request": {...}} (Version 1.62 and Local en_US are added when '
            "not sent). hotel.detail takes one hotel per call outside mainland China. "
            "Search method: hotel.detail for live searches (default), hotel.crawl.detail "
            "for a connection that pre-fetches (cache runs)."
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
        result = await call(connection, http, url, CONNECTION_TEST, CONNECTION_TEST_PAYLOAD)
        code, reason = error(result.data)
        if code != SUCCESS:
            raise SupplierApiError(
                f"eLong answered {code} to a one-city request.",
                supplier_code=code,
                supplier_message=reason,
            )
        return "eLong accepted the user, app key and secret from this server's IP address."
