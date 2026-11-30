"""OBLIX `availability` -> Travelrobot SearchHotel.

    POST {base}/v0/Hotel.svc/Rest/Json/SearchHotel     (base: https://api.bookingagora.com)

The client sends SearchHotel's body without the token, as cache-rate-supplier searches:

    {"filter": {"Hotels": [{"HotelCode": "1234"}, {"HotelCode": "5678"}],
                "CheckInDate": "15.01.2027", "CheckOutDate": "16.01.2027",
                "NationalityCode": "IQ",
                "Rooms": [{"Paxes": [{"Count": 2, "PaxType": 0}]}]}}

Dates are dd.MM.yyyy: 2027-01-15 is refused (GE0021 Invalid date). OBLIX adds
filter.Token and, when not sent:

- AdvancedOptions.Hotel: OnRequest "true", IsAsync "false", IsForCms "false".
- ShowMultipleRate "true": with "false" Travelrobot gives only the cheapest alternative
  of each hotel (17 of 33 hotels lost RO or BB, cache-rate-supplier's test).
- Markup: none (CalculationType 0, Amount 0, CurrencyCode "USD").

The answer is Travelrobot's JSON as it is: {"HasError": false, "Result": {"Hotels":
[{"Hotel": {"HotelCode"}, "Rooms": [{"RoomAlternatives": [{"BoardCode", "RoomName",
"TotalAmount", "CurrencyCode"}]}]}]}}.

At most 100 hotels per search (GE0006 "Max. Hotel Count :100"). One search takes 11 to
20 s whatever its size, and 100 hotels answered about 10 MB: at OBLIX's limit.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.travelrobothotel.request import Method, call

SPEC = OperationSpec("/v0/Hotel.svc/Rest/Json/SearchHotel", "POST")
METHOD = Method(
    wrapper="filter",
    auth_field="Token",
    nested_auth=True,
    defaults={
        "AdvancedOptions": {
            "Hotel": {"OnRequest": "true", "IsAsync": "false", "IsForCms": "false"}
        },
        "ShowMultipleRate": "true",
        "Markup": {"CalculationType": 0, "Amount": 0, "CurrencyCode": "USD"},
    },
)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.url, METHOD, payload)
