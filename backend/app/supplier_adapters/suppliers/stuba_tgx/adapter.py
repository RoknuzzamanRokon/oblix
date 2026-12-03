"""Stuba-TGX: Stuba through TravelgateX (Hotel-X GraphQL) supplier adapter.

Slug `stuba-tgx`. The slug `stuba` is kept for an adapter that calls Stuba directly.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         "Authorization: Apikey ...", and access / client / context settings
    request.py      GraphQL POST, client variables checks, TravelgateX error mapping
    operations/     one module per OBLIX operation, each with the query OBLIX sends
    docs/           where each fact comes from, limits, open questions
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
from app.supplier_adapters.suppliers.stuba_tgx.auth import (
    ACCESS,
    API_KEY,
    CLIENT,
    CONTEXT,
    tgx_settings,
)
from app.supplier_adapters.suppliers.stuba_tgx.operations import availability, content
from app.supplier_adapters.suppliers.stuba_tgx.request import graphql, graphql_error_text

# TravelgateX has no status call. The test counts the hotels of the access on the content
# host: a wrong key fails it (HTTP 401), and so does a GraphQL error (for example an
# access the key may not use). Searches go to another host with the same key.
CONNECTION_TEST_QUERY = (
    "query ($criteriaHotels: HotelXHotelListInput!) "
    "{ hotelX { hotels(criteria: $criteriaHotels) { count } } }"
)


@register
class StubaTgxAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="stuba-tgx",
        display_name="Stuba-TGX",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(API_KEY, CredentialType.API_KEY, "TravelgateX API key"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        auth_config_keys=(ACCESS, CLIENT, CONTEXT),
        notes=(
            "Base URL https://api-shopping.travelgate.com (searches); content goes to "
            "https://api.travelgatex.com. Allowed hosts: api-shopping.travelgate.com, "
            "api.travelgatex.com. Authentication settings access / client / context "
            "default to 32093 / globaltravel / RXML. Clients send GraphQL variables only."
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
        settings = tgx_settings(connection.auth_config)
        url = connection.endpoint(SupplierOperation.CONTENT).url
        variables = {"criteriaHotels": {"access": settings.access, "hotelCodes": ["0"]}}
        data, status = await graphql(connection, http, url, CONNECTION_TEST_QUERY, variables)
        error = graphql_error_text(data)
        if error is not None:
            raise SupplierApiError(
                f"TravelgateX refused the test for access {settings.access}: {error[:300]}",
                supplier_status=status,
            )
        return f"TravelgateX accepted the API key for access {settings.access}."
