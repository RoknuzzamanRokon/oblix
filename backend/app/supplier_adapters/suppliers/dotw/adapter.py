"""DOTW (WebBeds, DOTWconnect V4 XML) supplier adapter.

Listed in BUILTIN_MODULES, so the app loads it in every environment. Facts it relies on:
docs/README.md.

    adapter.py      contract, routing and the connection test (this file)
    auth.py         the <customer> login inside every request, MD5 password
    request.py      XML from the client's JSON, echo removal, DOTW error mapping
    operations/     one module per OBLIX operation (both use searchhotels)
    docs/           where each fact comes from, limits, open questions
"""

from __future__ import annotations

import datetime
from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract, AuthType, CredentialRequirement
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register
from app.supplier_adapters.suppliers.dotw.auth import COMPANY_CODE, PASSWORD, USERNAME
from app.supplier_adapters.suppliers.dotw.operations import availability, content
from app.supplier_adapters.suppliers.dotw.request import call


def connection_test_payload(today: datetime.date) -> dict[str, Any]:
    """Static content of hotel id 0, 30 days ahead (a past stay is error 107). DOTW checks
    the login and the IP address first: only those (or an HTTP error) fail the test."""
    start = today + datetime.timedelta(days=30)
    return {
        "request": {
            "bookingDetails": {
                "fromDate": start.isoformat(),
                "toDate": (start + datetime.timedelta(days=1)).isoformat(),
                "currency": 520,
                "rooms": {
                    "@no": "1",
                    "room": {
                        "@runno": "0",
                        "adultsCode": 1,
                        "children": {"@no": "0"},
                        "rateBasis": -1,
                    },
                },
            },
            "return": {
                "filters": {
                    "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
                    "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
                    "noPrice": True,
                    "c:condition": {
                        "a:condition": {
                            "fieldName": "hotelId",
                            "fieldTest": "equals",
                            "fieldValues": {"fieldValue": "0"},
                        }
                    },
                },
                "fields": {"field": "hotelName"},
            },
        }
    }


@register
class DotwAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="dotw",
        display_name="DOTW (WebBeds)",
        auth_types=(AuthType.CUSTOM,),
        credentials=(
            CredentialRequirement(USERNAME, CredentialType.USERNAME, "DOTW username"),
            CredentialRequirement(PASSWORD, CredentialType.PASSWORD, "DOTW password (plain)"),
            CredentialRequirement(COMPANY_CODE, CredentialType.OTHER, "DOTW company code (id)"),
        ),
        operations={
            SupplierOperation.AVAILABILITY: availability.SPEC,
            SupplierOperation.CONTENT: content.SPEC,
        },
        notes=(
            "Base URL https://us.dotwconnect.com, host only (allowed host "
            "us.dotwconnect.com). DOTW must whitelist the OBLIX server's IPv4 address. "
            'Clients send DOTW\'s <request> as JSON: {"request": {...}}; OBLIX adds the '
            "customer login and the searchhotels command."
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
        today = datetime.datetime.now(datetime.UTC).date()
        await call(connection, http, url, connection_test_payload(today))
        return "DOTW accepted the login and this server's IP address."
