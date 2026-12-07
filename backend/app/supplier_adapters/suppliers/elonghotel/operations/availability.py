"""OBLIX `availability` -> eLong hotel.detail (rooms, rate plans, prices, stock).

    GET {base}/rest?method=hotel.detail&...      (base: https://api.elong.com)

The client sends hotel.detail's data object, for example (live test 2026-12-07):

    {"Request": {"ArrivalDate": "2026-12-20", "DepartureDate": "2026-12-21",
                 "HotelIds": "61790171", "NumberOfAdults": 2,
                 "PaymentType": "All", "Options": "2"}}

- Dates are yyyy-MM-dd, the hotel's local date.
- HotelIds: a string, ids separated by commas. At most 10 hotels in mainland China, and
  **one** hotel anywhere else (eLong's documentation).
- Options "2" adds the room names; "12" adds each rate plan's cancellation rules
  (PrepayResult / GuaranteeResult).
- OBLIX refuses a Request without ArrivalDate, DepartureDate or HotelIds before any call.

The answer is eLong's JSON as it is: {"Code": "0", "Result": {"Count", "Hotels":
[{"HotelId", "LowRate", "CurrencyCode", "Rooms": [{"RoomId", "NameEn", "RatePlans":
[{"TotalRate", "CurrencyCode", "PaymentType", "NightlyRates": [{"Member", "Cost"}],
"meals": {...}}]}]}]}, "Guid"}. One hotel answered 465 KB (191 rate plans).
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.elonghotel.request import Method, call

SPEC = OperationSpec("/rest", "GET")
METHOD = Method("hotel.detail", required=("ArrivalDate", "DepartureDate", "HotelIds"))


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.url, METHOD, payload)
