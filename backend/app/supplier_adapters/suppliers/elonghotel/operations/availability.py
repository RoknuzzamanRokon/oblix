"""OBLIX `availability` -> eLong hotel.detail or hotel.crawl.detail (rooms, rate plans,
prices, stock).

    GET {base}/rest?method=hotel.detail&...      (base: https://api.elong.com)

Which of the two is the connection's "Search method" setting (`search_method`), default
hotel.detail. eLong asks real guests' searches to use hotel.detail and pre-fetching (cache
runs) hotel.crawl.detail: the same request and answer, each with its own rate limit, so
cache calls do not use up the live search's (eLong's hotel.detail docs; both answered the
same on 2026-12-08).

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

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AuthSetting, OperationSpec, SettingChoice
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.elonghotel.request import Method, call

SPEC = OperationSpec("/rest", "GET")
_REQUIRED = ("ArrivalDate", "DepartureDate", "HotelIds")
DETAIL = Method("hotel.detail", required=_REQUIRED)
CRAWL = Method("hotel.crawl.detail", required=_REQUIRED)
METHODS = {m.name: m for m in (DETAIL, CRAWL)}

SEARCH_METHOD = "search_method"
SEARCH_METHOD_SETTING = AuthSetting(
    SEARCH_METHOD,
    "Search method",
    description="The eLong method availability calls.",
    default=DETAIL.name,
    choices=(
        SettingChoice(DETAIL.name, "Live search for real guests: eLong's main search."),
        SettingChoice(
            CRAWL.name,
            "Pre-fetch / cache runs: the same answer, with its own rate limit, so cache "
            "calls do not use up the live search's.",
        ),
    ),
)


def method_of(connection: ResolvedConnection) -> Method:
    """The connection's search method; hotel.detail when it sets none."""
    name = str(connection.auth_config.get(SEARCH_METHOD) or DETAIL.name).strip()
    method = METHODS.get(name)
    if method is None:
        raise OblixError(
            ErrorCode.CREDENTIAL_CONFIGURATION_ERROR,
            f"The connection's search method '{name}' is not one of: {', '.join(METHODS)}.",
        )
    return method


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.url, method_of(connection), payload)
