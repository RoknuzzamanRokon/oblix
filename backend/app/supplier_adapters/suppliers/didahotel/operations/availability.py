"""OBLIX `availability` -> DidaTravel rate/pricesearch (by hotel id list).

    POST {base}/api/rate/pricesearch?$format=json      (base: https://apiint.didatravel.com)

The client sends Dida's body without "Header", as cache-rate-supplier searches:

    {"HotelIDList": ["123", "456"], "CheckInDate": "2027-01-15",
     "CheckOutDate": "2027-01-16", "IsRealTime": {"Value": true, "RoomCount": 1},
     "RealTimeOccupancy": {"AdultCount": 1, "ChildCount": 0, "ChildAgeDetails": []},
     "Currency": "USD", "Nationality": "SA"}

OBLIX adds "Header" with the ClientID and LicenseKey. The answer is Dida's JSON as it
is: {"Success": {"PriceDetails": {"HotelList": [{"HotelID", "RatePlanList": [{"RoomName",
"TotalPrice", "Currency", "RoomStatus", "PriceList": [{"MealType", "Price"}]}]}]}}}.
MealType 1 room only, 2 bed and breakfast; RoomStatus 1 available.

At most 50 hotel ids per search (51: error 2021 IncorrectHotelCount); one search takes
5 to 7 s. LowestPriceOnly cannot be used with IsRealTime (-2 Invalid Request Parameter).
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.didahotel.request import rate_call

SPEC = OperationSpec("/api/rate/pricesearch", "POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await rate_call(connection, http, endpoint.url, payload)
