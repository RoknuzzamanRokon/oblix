"""OBLIX `content` -> Tourmind HotelStaticList (static hotel data).

    POST {base}/v2/HotelStaticList

Built from the TMS API 2.0 documentation (no existing integration fetched Tourmind
content). The client sends, without RequestHeader (OBLIX adds it):

    {"HotelIds": [739867], "Lang": "en-US"}                       # given hotels
    {"CountryCode": "AE", "Lang": "en-US",
     "Pagination": {"PageIndex": 1, "PageSize": 200}}             # a whole country

- PageSize is at most 200 (more gives error 102).
- The answer is {"HotelStaticListResult": {"Hotels": [...], "Pagination": {"PageCount",
  "TotalCount"}}}; each hotel has HotelId, Name, Address, CityName, CountryCode, ...,
  the fields masterData-intoDB's _format_tourmindhotel_data reads.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.tourmindhotel.request import post

SPEC = OperationSpec("/v2/HotelStaticList", "POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await post(connection, http, endpoint.url, payload)
