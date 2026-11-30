"""OBLIX `content` -> DOTW searchhotels without prices (static content of hotels).

    POST {base}/gatewayV4.dotw

DOTW serves hotel content through the same searchhotels command, with noPrice true and
the fields to return. The client sends <request> (and "language") as JSON in xmltodict's
shape, as formatting_api's fetch_dotw_raw asks:

    {"language": "en",
     "request": {
        "bookingDetails": {
            "fromDate": "2026-12-15", "toDate": "2026-12-16", "currency": 520,
            "rooms": {"@no": "1", "room": {"@runno": "0", "adultsCode": 1,
                      "children": {"@no": "0"}, "rateBasis": -1}}},
        "return": {
            "getRooms": true,
            "filters": {
                "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
                "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
                "noPrice": true,
                "c:condition": {"a:condition": {"fieldName": "hotelId", "fieldTest": "equals",
                                                "fieldValues": {"fieldValue": "30"}}}},
            "fields": {"field": ["hotelName", "fullAddress", "description1", "images"],
                       "roomField": ["name", "roomInfo"]}}}}

The stay must not be in the past (error 107): formatting_api uses today and tomorrow
(UTC). formatting_api's field list is in docs/README.md. The answer is
{"result": {"successful": "TRUE", "hotels": {"hotel": {"@hotelid", "hotelName", ...}}}}.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.dotw.request import call

SPEC = OperationSpec("/gatewayV4.dotw", "POST", content_type="text/xml")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call(connection, http, endpoint.url, payload)
