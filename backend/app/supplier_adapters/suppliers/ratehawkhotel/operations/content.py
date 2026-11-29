"""OBLIX `content` -> RateHawk hotel information.

    POST {base}/api/b2b/v3/hotel/info/

The client sends {"id": "<RateHawk hotel id>", "language": "en"}, as formatting_api's
fetch_ratehawk_raw does, and gets the RateHawk answer back (without its `debug` block).
An unknown hotel comes back as {"status": "error", "error": "hotel_not_found"}.
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.ratehawkhotel.request import post

PATH = "/api/b2b/v3/hotel/info/"
SPEC = OperationSpec(PATH, "POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    if not payload.get("id") and not payload.get("hid"):
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            "'id' is required: the RateHawk hotel ID, for example \"test_hotel\".",
        )
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await post(connection, http, endpoint.url, payload)
