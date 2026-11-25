"""Mock supplier adapter for local development and end-to-end tests.

Talks to `scripts/mock_supplier.py` (or any server with the same contract). Registered
only outside production.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters.base.adapter import (
    AdapterResult,
    SupplierAdapter,
    check_response,
    parse_body,
)
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import (
    AdapterContract,
    AuthType,
    CredentialRequirement,
    OperationSpec,
)
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.registry import register


@register
class MockSupplierAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="mock",
        display_name="OBLIX Mock Supplier",
        auth_types=(AuthType.BASIC, AuthType.API_KEY),
        credentials=(
            CredentialRequirement(
                "agency_code", CredentialType.OTHER, "Agency code sent as X-Agency-Code"
            ),
        ),
        operations={
            SupplierOperation.AVAILABILITY: OperationSpec("/availability"),
            SupplierOperation.SEARCH: OperationSpec("/search"),
            SupplierOperation.BOOKING: OperationSpec("/bookings"),
            SupplierOperation.CANCEL: OperationSpec("/cancellations"),
        },
        notes="Local/testing only. Run backend/scripts/mock_supplier.py on 127.0.0.1:9100.",
    )

    async def _call(
        self,
        operation: SupplierOperation,
        connection: ResolvedConnection,
        payload: dict[str, Any],
        http: SupplierHttp,
        *,
        idempotent: bool,
    ) -> AdapterResult:
        endpoint = connection.endpoint(operation)
        response = await http.request(
            endpoint.http_method,
            endpoint.url,
            json=payload,
            headers={"X-Agency-Code": connection.secrets["agency_code"]},
            idempotent=idempotent,
        )
        check_response(response)
        return AdapterResult(data=parse_body(response), supplier_status=response.status_code)

    async def op_availability(
        self, connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
    ) -> AdapterResult:
        return await self._call(
            SupplierOperation.AVAILABILITY, connection, payload, http, idempotent=True
        )

    async def op_search(
        self, connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
    ) -> AdapterResult:
        return await self._call(
            SupplierOperation.SEARCH, connection, payload, http, idempotent=True
        )

    async def op_booking(
        self, connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
    ) -> AdapterResult:
        return await self._call(
            SupplierOperation.BOOKING, connection, payload, http, idempotent=False
        )

    async def op_cancel(
        self, connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
    ) -> AdapterResult:
        return await self._call(
            SupplierOperation.CANCEL, connection, payload, http, idempotent=False
        )

    async def test_connection(self, connection: ResolvedConnection, http: SupplierHttp) -> str:
        url = connection.base_url.rstrip("/") + "/ping"
        response = await http.request(
            "GET",
            url,
            headers={"X-Agency-Code": connection.secrets["agency_code"]},
            idempotent=True,
        )
        check_response(response)
        return "Mock supplier accepted the credentials."
