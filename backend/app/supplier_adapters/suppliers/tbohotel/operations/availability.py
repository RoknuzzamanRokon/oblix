"""OBLIX `availability` -> TBO Hotel API Search.

    POST {base}/HotelAPI/Search

The client sends TBO's search body, for example (as cache-rate-supplier searches):

    {"CheckIn": "2027-01-15", "CheckOut": "2027-01-16",
     "HotelCodes": "1000000,1000001", "GuestNationality": "BD",
     "PreferredCurrencyCode": "USD", "PaxRooms": [{"Adults": "2"}],
     "Filters": {"Refundable": "all", "NoOfRooms": 0, "MealType": "All"}}

ResponseTime 23 and IsDetailedResponse false are added when not sent. The answer is
TBO's JSON as it is: {"Status": {"Code": 200, ...}, "HotelResult": [{"HotelCode",
"Currency", "Rooms": [{"Name": [...], "MealType", "TotalFare", ...}]}]}.

- HotelCodes is one string, codes joined with ","; TBO recommends 100 per search.
- Filters.NoOfRooms 0 asks every room of a hotel; with 1 TBO answers one room per hotel.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.tbohotel.request import post

SPEC = OperationSpec("/HotelAPI/Search", "POST")
DEFAULTS: dict[str, Any] = {"ResponseTime": 23, "IsDetailedResponse": False}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await post(http, endpoint.url, DEFAULTS, payload)
