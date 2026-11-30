"""MG Holiday (MG Bedbank, Jarvis API) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the "Login" object inside every request body
    request.py      JSON POST, MG error mapping (status false + errorCode)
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
from app.supplier_adapters.suppliers.mgholiday.auth import AGENCY_CODE, PASSWORD, USERNAME
from app.supplier_adapters.suppliers.mgholiday.operations import availability, content
from app.supplier_adapters.suppliers.mgholiday.request import post

# MG has no status call. The test asks for the details of hotel CA10000533 (the hotel
# raw_content_create asks for): JRVXML003 (asked twice) fails it, and so does JRVXML210
# (no credit); any other answer, even "not found", means the login was accepted.
CONNECTION_TEST_PAYLOAD = {"HotelCode": "CA10000533"}


@register
class MgHolidayAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="mgholiday",
        display_name="MG Holiday (MG Bedbank)",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(AGENCY_CODE, CredentialType.OTHER, "MG agency code"),
            CredentialRequirement(USERNAME, CredentialType.USERNAME, "MG user name"),
            CredentialRequirement(PASSWORD, CredentialType.PASSWORD, "MG password"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://jarvisxml.mgbedbank.com (allowed host jarvisxml.mgbedbank.com). "
            "Clients send MG's JSON body without Login; OBLIX adds it."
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
        await post(connection, http, url, content.DEFAULTS, dict(CONNECTION_TEST_PAYLOAD))
        return "MG Holiday accepted the agency code, user name and password."
