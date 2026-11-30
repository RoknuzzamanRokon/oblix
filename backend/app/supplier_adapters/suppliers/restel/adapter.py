"""Restel (hotelresb2b XML) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the credential form fields, and afiliacion / usuario in <parametros>
    request.py      the <peticion> XML, form POST, XML -> JSON, Restel error mapping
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
from app.supplier_adapters.suppliers.restel.auth import (
    AFILIACIO,
    CLAUSU,
    CODIGOUSU,
    SECACC,
    USUARIO,
)
from app.supplier_adapters.suppliers.restel.operations import availability, content
from app.supplier_adapters.suppliers.restel.request import call

# Restel has no status call. The test asks for the information of hotel 000001: a wrong
# codigousu, clausu or afiliacio gives "Identificación Incorrecta" (an OBLIX auth
# failure); any other answer, even an error about the hotel, means they were accepted.
# A wrong secacc cannot be found this way: Restel reports nothing for it.
CONNECTION_TEST_PAYLOAD = {"parametros": {"codigo": "000001"}}


@register
class RestelAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="restel",
        display_name="Restel",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(CODIGOUSU, CredentialType.USERNAME, "Restel codigousu"),
            CredentialRequirement(CLAUSU, CredentialType.PASSWORD, "Restel clausu"),
            CredentialRequirement(AFILIACIO, CredentialType.OTHER, "Restel afiliacio"),
            CredentialRequirement(SECACC, CredentialType.SECRET, "Restel secacc"),
            CredentialRequirement(USUARIO, CredentialType.USERNAME, "Restel usuario"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://xml.hotelresb2b.com (allowed host xml.hotelresb2b.com). "
            'Clients send the <parametros> element as JSON: {"parametros": {...}}.'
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
        await call(connection, http, url, content.SERVICE, CONNECTION_TEST_PAYLOAD)
        return (
            "Restel accepted the codigousu, clausu and afiliacio. A wrong secacc is not "
            "reported: searches then answer without hotels."
        )
