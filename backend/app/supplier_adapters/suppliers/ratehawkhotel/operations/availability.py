"""OBLIX `availability` -> RateHawk search by hotel IDs (SERP hotels).

    POST {base}/api/b2b/v3/search/serp/hotels/

The client sends the RateHawk body and gets the RateHawk answer back (without its
`debug` block). For example, as cache-rate-supplier sends it:

    {"checkin": "2027-01-15", "checkout": "2027-01-17", "residency": "AE",
     "currency": "USD", "language": "en", "guests": [{"adults": 2}],
     "timeout": 20, "ids": ["hotel_one", "hotel_two"]}

- Up to 300 ids per request (301 gives HTTP 400).
- `timeout` is how long RateHawk waits for its own suppliers; keep it below the
  connection's timeout.
- RateHawk can answer 200 with {"status": "error", "error": "..."}; that comes back to
  the client as it is.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.ratehawkhotel.request import post

PATH = "/api/b2b/v3/search/serp/hotels/"
SPEC = OperationSpec(PATH, "POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await post(connection, http, endpoint.url, payload)
