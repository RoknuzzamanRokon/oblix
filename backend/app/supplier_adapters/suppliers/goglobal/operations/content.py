"""OBLIX `content` -> GoGlobal HOTEL_INFO_REQUEST (requestType 6).

    POST {base}/xmlwebservice.asmx

The client sends <Main> as JSON, as formatting_api's fetch_goglobal_raw asks:

    {"Main": {"InfoHotelId": 12345, "InfoLanguage": "en"}}

Version 2.2 is added when not sent. GoGlobal answers XML; OBLIX returns it as JSON in
xmltodict's shape, {"Root": {"Header": {...}, "Main": {...}}}, the same dict
fetch_goglobal_raw returns (without Agency and User in the Header).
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
OPERATION = GoGlobalOperation("HOTEL_INFO_REQUEST", 6, {"@Version": "2.2"})


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call(connection, http, endpoint.url, OPERATION, payload)
