"""OBLIX `content` -> MG Holiday GetHotelDetail.

    POST {base}/1.0/Hotel/GetHotelDetail

The client sends MG's body without Login, as formatting_api's fetch_mgholiday_raw asks:

    {"HotelCode": "CA10000533"}

Language "En" and DetailLevel "full" are added when not sent. The answer is MG's JSON as
it is: {"status": true, "hotel": {"hotelCode", ...}}; fetch_mgholiday_raw keeps "hotel".
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.mgholiday.request import post

SPEC = OperationSpec("/1.0/Hotel/GetHotelDetail", "POST")
DEFAULTS: dict[str, Any] = {"Language": "En", "DetailLevel": "full"}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await post(connection, http, endpoint.url, DEFAULTS, payload)
