"""OBLIX `content` -> TBO Hotel API Hoteldetails.

    POST {base}/HotelAPI/Hoteldetails

The client sends TBO's body, as formatting_api's fetch_tbohotel_raw asks:

    {"Hotelcodes": "1000000"}

Language "en" is added when not sent. The answer is TBO's JSON as it is:
{"Status": {"Code": 200, ...}, "HotelDetails": [{...}]}, the same dict
fetch_tbohotel_raw returns.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.tbohotel.request import post

SPEC = OperationSpec("/HotelAPI/Hoteldetails", "POST")
DEFAULTS: dict[str, Any] = {"Language": "en"}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await post(http, endpoint.url, DEFAULTS, payload)
