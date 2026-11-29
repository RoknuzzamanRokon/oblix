"""OBLIX `availability` -> Agoda Affiliate Lite API v4, property availability.

    POST https://affiliateapi7643.agoda.com/api/v4/property/availability

The client sends the Agoda body and gets the Agoda response back; OBLIX translates
neither. For example (as cache-rate-supplier sends it):

    {"waitTime": 20,
     "criteria": {"propertyIds": [12345, 67890], "checkIn": "2027-01-15",
                  "checkOut": "2027-01-17", "rooms": 1, "adults": 2, "children": 0,
                  "language": "en-us", "currency": "USD"},
     "features": {"extra": ["rateDetail", "content"]}}

- Up to 100 propertyIds; with more than 30, Agoda returns only the cheapest room of each
  hotel.
- waitTime has to stay below the connection's timeout, or OBLIX gives up first.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.agoda.request import call_api

SPEC = OperationSpec("/api/v4/property/availability", "POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call_api(connection, http, endpoint.url, payload)
