"""How HyperGuest operations call HyperGuest, and how its errors become OBLIX errors.

Both hosts take the account's token as `Authorization: Bearer <token>`:

- search-api.hyperguest.io (availability): the parameters go in the query string of a
  POST without a body. A GET works the same; a JSON body is not read ("Hotel list is
  missing").
- hg-static.hyperguest.com (content): a GET of /{hotelId}/property-static.json.

Errors are JSON {"error", "errorCode", "errorDetails": [{"message", "field", ...}]}
(live, 2026-12-23):

    search  HTTP 401 SN.401 "Invalid authorization"          wrong or no token
            HTTP 400 SN.400 "Validation Error"               errorDetails names the field
            HTTP 500 SN.500 "Number of properties per request cannot exceed 250"
    static  HTTP 500 MP.401 "Invalid authorization"          wrong or no token
            HTTP 500 MP.undefined "property with Id ... was not found"

The static host answers every error with HTTP 500, so its code and text decide: an
invalid token is an authentication failure and an unknown hotel is not worth asking
again, while any other 500 is.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.supplier_adapters.base.adapter import AdapterResult, parse_json_body, supplier_reason
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp

TOKEN = "token"
HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}
WRONG_TOKEN = "HyperGuest rejected the token."
INVALID_AUTHORIZATION = "invalid authorization"
NOT_FOUND = "was not found"
TOO_MANY_HOTELS = "cannot exceed"


def _details(response: httpx.Response) -> str | None:
    """HyperGuest's errorDetails as "message (field)", joined: what was wrong."""
    try:
        body = response.json()
    except ValueError:
        return None
    items = body.get("errorDetails") if isinstance(body, dict) else None
    parts: list[str] = []
    for item in items if isinstance(items, list) else []:
        if isinstance(item, dict) and isinstance(item.get("message"), str):
            field = item.get("field")
            parts.append(
                f"{item['message']} ({field})" if isinstance(field, str) else item["message"]
            )
    return "; ".join(parts[:5]) or None


def check(response: httpx.Response) -> None:
    """Raise the OBLIX error for a HyperGuest error answer; do nothing for a success."""
    status = response.status_code
    if status < 300:
        return
    code, message = supplier_reason(response)
    text = (message or "").lower()
    if status in (401, 403) or (code or "").endswith(".401") or INVALID_AUTHORIZATION in text:
        raise SupplierAuthError(
            WRONG_TOKEN, supplier_status=status, supplier_code=code, supplier_message=message
        )
    details = _details(response)
    if NOT_FOUND in text:
        raise SupplierApiError(
            "HyperGuest has no property with this id.",
            supplier_status=status,
            supplier_code=code,
            supplier_message=message,
            retryable=False,
        )
    if TOO_MANY_HOTELS in text:
        raise SupplierApiError(
            "HyperGuest takes at most 250 hotels per search.",
            supplier_status=status,
            supplier_code=code,
            supplier_message=message,
            retryable=False,
        )
    if status == 400:
        raise SupplierApiError(
            "HyperGuest refused the request" + (f": {details}." if details else "."),
            supplier_status=status,
            supplier_code=code,
            supplier_message=details or message,
        )
    raise SupplierApiError(
        "HyperGuest returned an error.",
        supplier_status=status,
        supplier_code=code,
        supplier_message=details or message,
    )


async def call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    method: str,
    url: str,
    params: dict[str, Any] | None = None,
) -> AdapterResult:
    """One read call with the token; HyperGuest's JSON comes back as it is."""
    headers = {**HEADERS, "Authorization": f"Bearer {connection.secrets[TOKEN].strip()}"}
    response = await http.request(method, url, headers=headers, params=params, idempotent=True)
    check(response)
    return AdapterResult(data=parse_json_body(response), supplier_status=response.status_code)
