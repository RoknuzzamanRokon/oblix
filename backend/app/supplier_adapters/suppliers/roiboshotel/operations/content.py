"""OBLIX `content` -> Roibos (Juniper) HotelContent.

    POST {base}/webservice/jp/operations/staticdatatransactions.asmx

The client sends <HotelContentRQ> without <Login>, as JSON in xmltodict's shape, as
formatting_api's fetch_roiboshotel_raw asks:

    {"HotelContentRQ": {"HotelContentList": {"Hotel": {"@Code": "JP046300"}}}}

OBLIX adds Version "1" and Language "en" when not sent. The answer is {"ContentRS":
{"Contents": {"HotelContent": {...}}}}; fetch_roiboshotel_raw counts a HotelContent with
only attributes (Code, JPCode) as "no data found", and reads the reason in
ContentRS/Warnings.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.roiboshotel.request import JuniperMethod, call

SPEC = OperationSpec(
    "/webservice/jp/operations/staticdatatransactions.asmx", "POST", content_type="text/xml"
)
METHOD = JuniperMethod(
    name="HotelContent",
    request="HotelContentRQ",
    response="ContentRS",
    defaults={"@Version": "1", "@Language": "en"},
)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call(connection, http, endpoint.url, METHOD, payload)
