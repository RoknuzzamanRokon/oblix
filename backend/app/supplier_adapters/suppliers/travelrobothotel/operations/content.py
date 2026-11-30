"""OBLIX `content` -> Travelrobot GetHotelDetails (one hotel).

    POST {base}/v0/Hotel.svc/Rest/Json/GetHotelDetails

The client sends GetHotelDetails' body without the token, as formatting_api's
fetch_travelrobothotel_raw asks:

    {"request": {"ProductCode": "1234"}}

OBLIX adds request.TokenCode. The answer is Travelrobot's JSON as it is: {"HasError",
"Result": {...}}; fetch_travelrobothotel_raw counts a missing Result as "no data found".
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.travelrobothotel.request import Method, call

SPEC = OperationSpec("/v0/Hotel.svc/Rest/Json/GetHotelDetails", "POST")
METHOD = Method(wrapper="request", auth_field="TokenCode", nested_auth=False)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call(connection, http, endpoint.url, METHOD, payload)
