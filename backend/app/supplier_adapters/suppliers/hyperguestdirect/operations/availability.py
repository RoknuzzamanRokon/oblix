"""OBLIX `availability` -> HyperGuest Search API 2.0.

    POST https://search-api.hyperguest.io/2.0/?checkIn=...&nights=...&guests=...&hotelIds=...

The client sends HyperGuest's query parameters as a JSON object; OBLIX puts them in the
query string of a POST without a body, as HyperGuest's own example does. For example
(live, 2026-12-23):

    {"checkIn": "2027-05-13", "nights": 1, "guests": "2", "customerNationality": "IQ",
     "hotelIds": "78784,72786"}

- Required (HyperGuest answers SN.400 without them, so OBLIX refuses the call first):
  checkIn (YYYY-MM-DD, not before today), nights, guests, hotelIds.
  customerNationality is optional: the same search without it answered the same.
- hotelIds: HyperGuest's comma-separated ids, or a list that OBLIX joins with commas. At
  most 250: more answers SN.500 "Number of properties per request cannot exceed 250".
- guests: one group per room, rooms separated by "."; a group is the adults, then "-" and
  the children's ages separated by ",". "2-5,8.1": a room for two adults with children
  of 5 and 8, and a room for one adult (each room's searchedPax in the answer shows how
  HyperGuest read it). "x" answers SN.400 "Invalid pax syntax".
- Every other parameter goes to HyperGuest as it is. `currency` changed nothing: each
  hotel answers in its own currency (AED, EUR, PLN, ...).
- The answer is HyperGuest's JSON as it is: {"results": [{"propertyId", "propertyInfo",
  "remarks", "rooms": [{"roomName", "searchedPax", "ratePlans": [{"board", "prices",
  "payment", "cancellationPolicies", "nightlyBreakdown", ...}]}]}], "timeStamp"}. A hotel
  without rooms has "rooms": []; an unknown id is left out.
- Size: one Dubai hotel with 195 rate plans is 1.9 MB; 250 hotels were 14 MB in 17.5 s.
"""

from __future__ import annotations

import re
from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.hyperguestdirect.request import call

SPEC = OperationSpec("/2.0/", "POST")
REQUIRED = ("checkIn", "nights", "guests", "hotelIds")
HOTEL_IDS = "hotelIds"
MAX_HOTELS = 250
EXAMPLE = (
    '{"checkIn": "2027-05-13", "nights": 1, "guests": "2", "customerNationality": "IQ", '
    '"hotelIds": "78784,72786"}'
)

_ID_RE = re.compile(r"\d{1,15}")


def _scalar(value: Any) -> bool:
    return isinstance(value, (str, int, float)) and not isinstance(value, bool)


def hotel_ids(value: Any) -> str:
    """The ids as HyperGuest takes them: digits joined by commas, at most MAX_HOTELS."""
    items = value.split(",") if isinstance(value, str) else value
    ids: list[str] = []
    if isinstance(items, list):
        for item in items:
            if isinstance(item, str):
                ids.append(item.strip())
            elif isinstance(item, int) and not isinstance(item, bool):
                ids.append(str(item))
            else:
                ids.append("")
    if not ids or not all(_ID_RE.fullmatch(hotel) for hotel in ids):
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            f"'{HOTEL_IDS}' must be HyperGuest hotel ids, for example \"78784,72786\" or "
            "[78784, 72786].",
        )
    if len(ids) > MAX_HOTELS:
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            f"HyperGuest takes at most {MAX_HOTELS} hotels per search; this one has "
            f"{len(ids)}. Split the list.",
        )
    return ",".join(ids)


def query(payload: dict[str, Any]) -> dict[str, Any]:
    """The query string HyperGuest gets: the client's parameters, checked."""
    missing = [key for key in REQUIRED if payload.get(key) in (None, "", [])]
    if missing:
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            f"Send HyperGuest's search parameters; missing: {', '.join(missing)}. "
            f"For example {EXAMPLE}.",
        )
    params: dict[str, Any] = {}
    for key, value in payload.items():
        if key == HOTEL_IDS:
            params[key] = hotel_ids(value)
        elif _scalar(value):
            params[key] = value
        else:
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                f"Parameter '{key}' must be a string or a number: it goes in the query string.",
            )
    return params


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.http_method, endpoint.url, query(payload))
