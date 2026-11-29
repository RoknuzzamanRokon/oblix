"""OBLIX `availability` -> eBookingCenter hotel search (synchronous).

    POST {base}/tbs/reseller/api/hotels/v1/search/sync

The client sends the eBookingCenter body and gets the answer back unchanged. For
example, as cache-rate-supplier sends it:

    {"checkIn": "2027-01-15", "checkOut": "2027-01-17",
     "occupancy": {"rooms": [{"adults": "2", "childrenAges": []}], "leaderNationality": 533},
     "sellingChannel": "B2B", "accommodation": [12345, 67890], "language": "en_GB"}

- Up to 200 accommodation ids (more gives HTTP 400); 200 take about 20 seconds.
- The token needs the scope read:hotels-search.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.ebookinghotel.auth import SEARCH_SCOPE
from app.supplier_adapters.suppliers.ebookinghotel.request import post

SPEC = OperationSpec("/tbs/reseller/api/hotels/v1/search/sync", "POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await post(connection, http, endpoint.url, payload, scope=SEARCH_SCOPE)
