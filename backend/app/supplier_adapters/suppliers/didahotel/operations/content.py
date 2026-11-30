"""OBLIX `content` -> DidaTravel static API hotel/details.

    POST https://static-apiint.didatravel.com/api/v1/hotel/details   (another host)

The client sends Dida's body, as formatting_api's fetch_didahotel_raw asks:

    {"hotelIds": [123]}

OBLIX adds language "en-US" when not sent, and the Basic authorization of the static
API. The answer is Dida's JSON as it is: {"data": [...], ...}; formatting_api counts an
answer without "data" as "no data found".
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.didahotel.request import static_call

STATIC_BASE_URL = "https://static-apiint.didatravel.com"
SPEC = OperationSpec("/api/v1/hotel/details", "POST", default_base_url=STATIC_BASE_URL)
DEFAULTS: dict[str, Any] = {"language": "en-US"}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await static_call(connection, http, endpoint.url, DEFAULTS, payload)
