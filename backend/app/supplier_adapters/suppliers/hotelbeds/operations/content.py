"""OBLIX `content` -> Hotelbeds Content API, Hotel details.

    GET /hotel-content-api/1.0/hotels/{hotelCodes}/details

The client sends, for example,

    {"hotelCodes": [1067, 1070], "language": "ENG", "useSecondaryLanguage": false}

`hotelCodes` (a list, or the Hotelbeds form "1067,1070") fills the path; every other
key becomes a query parameter. The Hotelbeds response comes back as-is.

When a connection overrides the content path with one that has no {hotelCodes} (for
example /hotel-content-api/1.0/hotels, the paged hotel list), the whole payload becomes
the query string instead.

Hotelbeds asks for content to be downloaded in batches and stored, not fetched for every
search: see ../docs/README.md.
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
from app.supplier_adapters.suppliers.hotelbeds.request import send_payload

CODES_KEY = "hotelCodes"
CODES_PLACEHOLDER = "{hotelCodes}"
SPEC = OperationSpec(f"/hotel-content-api/1.0/hotels/{CODES_PLACEHOLDER}/details", "GET")

_CODE_RE = re.compile(r"\d+")


def hotel_codes(value: Any) -> str:
    """Hotel codes as Hotelbeds wants them in the path: digits joined by commas. Anything
    else is rejected, so nothing but codes can reach the URL path."""
    items = value.split(",") if isinstance(value, str) else value
    codes: list[str] = []
    if isinstance(items, list):
        for item in items:
            if isinstance(item, str):
                codes.append(item.strip())
            elif isinstance(item, int) and not isinstance(item, bool):
                codes.append(str(item))
            else:
                codes.append("")
    if not codes or not all(_CODE_RE.fullmatch(code) for code in codes):
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            f"'{CODES_KEY}' must be a list of Hotelbeds hotel codes, for example [1067, 1070].",
        )
    return ",".join(codes)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    if CODES_PLACEHOLDER not in endpoint.url:
        return await send_payload(connection, http, endpoint, payload, idempotent=True)
    params = dict(payload)
    codes = hotel_codes(params.pop(CODES_KEY, None))
    endpoint = replace(endpoint, url=endpoint.url.replace(CODES_PLACEHOLDER, codes))
    return await send_payload(connection, http, endpoint, params, idempotent=True)
