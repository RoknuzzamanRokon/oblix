"""OBLIX `availability` -> GoGlobal HOTEL_SEARCH_REQUEST (requestType 11).

    POST {base}/xmlwebservice.asmx

The client sends <Main> as JSON, for example (as cache-rate-supplier searches):

    {"Main": {"@Currency": "USD", "SortOrder": 1, "Nationality": "ES",
              "Hotels": {"HotelId": [12345, 67890]},
              "ArrivalDate": "2027-01-15", "Nights": 2,
              "Rooms": {"Room": {"@Adults": 2, "@RoomCount": 1, "@ChildCount": 0}}}}

Version 2.4 and ResponseFormat JSON are added when not sent, so the answer is GoGlobal's
own JSON: {"Header": {...}, "Hotels": [{"HotelCode", "Offers": [...]}, ...]}.

- Up to 500 HotelId (501 gives error 144) in at most about 150 cities (more gives 220).
- 219 means GoGlobal's search rate limit; OBLIX reports it as a supplier error.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.goglobal.request import GoGlobalOperation, call

SPEC = OperationSpec("/xmlwebservice.asmx", "POST", "application/soap+xml")
OPERATION = GoGlobalOperation(
    "HOTEL_SEARCH_REQUEST", 11, {"@Version": "2.4", "@ResponseFormat": "JSON"}
)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.url, OPERATION, payload)
