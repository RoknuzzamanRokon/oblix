"""OBLIX `content` -> TassPro HotelInfo (one hotel).

    POST {base}/api/v2/hotel/hotel-Info

The client sends TassPro's body, as formatting_api's fetch_oryxhotel_raw asks:

    {"hotelCode": "4999"}

The PDF says hotelCode and systemId are the same field (the systemId of
HotelsInfoByDestinationId, the hotel_id of s_oryxhotel_master); a body with neither is
refused before any call.

The answer is TassPro's JSON as it is: {"isSuccess", "statusCode", "exceptionMessage",
"errors", "generalInfo", "hotelInformation": {"systemId", "name", "address", "geocode",
"rating", "imageUrls", "masterHotelAmenities", "masterRoomAmenities", ...}} (12.6 KB for
Jumeirah Beach Hotel). A hotel TassPro has no data for answers isSuccess false,
statusCode 404 "No results found! ..."; formatting_api counts that as no data.
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.oryxhotel.request import call

SPEC = OperationSpec("/api/v2/hotel/hotel-Info", "POST")
HOTEL_KEYS = ("hotelCode", "systemId")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    if all(payload.get(key) in (None, "") for key in HOTEL_KEYS):
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            'Send TassPro\'s HotelInfo body with the hotel: {"hotelCode": "4999"}.',
        )
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call(connection, http, endpoint.url, payload)
