"""OBLIX `availability` -> Rapid Shopping, property availability.

    GET {base}/v3/properties/availability?checkin=...&property_id=1&property_id=2...

The client's payload becomes the query string; a list repeats the parameter. For
example, as cache-rate-supplier asks:

    {"checkin": "2027-01-15", "checkout": "2027-01-16", "occupancy": "2",
     "currency": "USD", "country_code": "BD", "language": "en-US",
     "sales_channel": "website", "sales_environment": "hotel_only",
     "supply_source": "expedia", "rate_plan_count": 10,
     "property_id": ["1234", "5678"]}

- Up to 250 property_id per call (about 1.5 seconds for 250).
- The answer is Rapid's JSON list of properties, as it is.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.ean.request import get

SPEC = OperationSpec("/v3/properties/availability", "GET")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await get(connection, http, endpoint.url, payload)
