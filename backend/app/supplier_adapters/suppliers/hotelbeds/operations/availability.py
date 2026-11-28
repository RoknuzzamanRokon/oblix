"""OBLIX `availability` -> Hotelbeds Booking API, Availability.

    POST /hotel-api/1.0/hotels

The client sends the Hotelbeds request body and gets the Hotelbeds response back; OBLIX
translates neither. Searches are by hotel code (up to 2,000 per request):

    {"stay": {"checkIn": "2027-06-15", "checkOut": "2027-06-16"},
     "occupancies": [{"rooms": 1, "adults": 2, "children": 0}],
     "hotels": {"hotel": [1067, 1070]}}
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
