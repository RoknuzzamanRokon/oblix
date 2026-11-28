"""OBLIX `availability` -> Hotelbeds Booking API, Availability.

The client sends the Hotelbeds request body as-is and gets the Hotelbeds response back
as-is; OBLIX does not translate either.

DRAFT: path and method to confirm in ../docs/README.md.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.hotelbeds.request import send_payload

SPEC = OperationSpec("/hotel-api/1.0/hotels", http_method="POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await send_payload(connection, http, endpoint, payload, idempotent=True)
