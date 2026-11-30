"""OBLIX `content` -> Paximum GetProductInfo (one hotel).

    POST {base}/v2/api/productservice/getproductinfo

The client sends Paximum's GetProductInfo body, as formatting_api's fetch_paximum_raw
asks:

    {"product": "100021"}

OBLIX adds productType 2 (hotel), ownerProvider 2 and culture "en-US" when not sent.
ownerProvider is the hotel's `provider` in a PriceSearch answer; SAN TSG's documentation
says it is needed only when the agency has several providers.

The answer is Paximum's JSON as it is: {"header": {"success", "messages"}, "body":
{"hotel": {...}}}. formatting_api counts success false, or the message
RoomDetailNotFound, as "no data found".
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.paximumhotel.request import post

SPEC = OperationSpec("/v2/api/productservice/getproductinfo", "POST")
DEFAULTS: dict[str, Any] = {"productType": 2, "ownerProvider": 2, "culture": "en-US"}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await post(connection, http, endpoint.url, DEFAULTS, payload)
