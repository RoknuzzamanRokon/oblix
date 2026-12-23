"""OBLIX `content` -> HyperGuest static data, one property.

    GET https://hg-static.hyperguest.com/{hotelId}/property-static.json   (another host)

HyperGuest takes no body: the hotel is in the path, as formatting_api's
fetch_hyperguestdirect_raw asks. The client sends

    {"hotelId": "72786"}

and OBLIX puts the id in the path. The answer is HyperGuest's JSON as it is: {"id",
"name", "rating", "status", "coordinates", "location", "contact", "facilities", "rooms",
"images", "descriptions", ...} (475 KB for Millennium Plaza Downtown Hotel). An unknown
id answers HTTP 500 "property with Id ... was not found": a SUPPLIER_API_ERROR that is
not retryable.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.hyperguestdirect.request import call

STATIC_BASE_URL = "https://hg-static.hyperguest.com"
HOTEL_ID = "hotelId"
PLACEHOLDER = "{hotelId}"
SPEC = OperationSpec(
    f"/{PLACEHOLDER}/property-static.json", "GET", default_base_url=STATIC_BASE_URL
)

_ID_RE = re.compile(r"\d{1,15}")


def hotel_id(payload: dict[str, Any]) -> str:
    """The one hotel id of the body; only digits, so nothing else reaches the URL path."""
    value = payload.get(HOTEL_ID)
    if isinstance(value, int) and not isinstance(value, bool):
        value = str(value)
    if set(payload) != {HOTEL_ID} or not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            'Send one HyperGuest hotel id: {"hotelId": "72786"}.',
        )
    return value


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    hotel = hotel_id(payload)
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    if PLACEHOLDER not in endpoint.url:
        raise OblixError(
            ErrorCode.ENDPOINT_CONFIGURATION_ERROR,
            f"The content path must hold {PLACEHOLDER}, for example "
            f"/{PLACEHOLDER}/property-static.json.",
        )
    endpoint = replace(endpoint, url=endpoint.url.replace(PLACEHOLDER, hotel))
    return await call(connection, http, endpoint.http_method, endpoint.url)
