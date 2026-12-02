"""How EAN operations call Rapid, and how its errors become OBLIX errors.

Both operations are GETs: the client's payload becomes the query string, and a list
becomes a repeated parameter (property_id=1&property_id=2), which is how Rapid takes
several properties.

Rapid's error bodies carry a `fields` list that repeats the API key (noted in
cache-rate-supplier). OBLIX never passes the body on: an error carries only the
reason fields (`type`, `message`), never `fields`.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.ean.auth import authorization_header

_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}
_SCALARS = (str, int, float, bool)


def query_params(payload: dict[str, Any]) -> dict[str, Any]:
    for key, value in payload.items():
        items = value if isinstance(value, list) else [value]
        if not all(isinstance(item, _SCALARS) for item in items):
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                f"Parameter '{key}' must be a string, number, boolean or a list of them.",
            )
    return payload


def check(response: httpx.Response) -> None:
    status = response.status_code
    if status == 401:
        raise SupplierAuthError(
            "EAN rejected the API key or signature. Check the key, the secret and the server clock."
        )
    if status == 403:
        raise SupplierAuthError("EAN does not allow this API key to use this endpoint.")
    if status == 429:
        raise SupplierApiError("EAN rate limit exceeded.", supplier_status=429)
    check_response(response)


async def send(
    connection: ResolvedConnection, http: SupplierHttp, url: str, params: dict[str, Any]
) -> httpx.Response:
    """GET with a fresh signature; returns the response unchecked."""
    headers = {**_HEADERS, **authorization_header(connection.secrets)}
    return await http.request(
        "GET", url, headers=headers, params=query_params(params), idempotent=True
    )


async def get(
    connection: ResolvedConnection, http: SupplierHttp, url: str, params: dict[str, Any]
) -> AdapterResult:
    response = await send(connection, http, url, params)
    check(response)
    return AdapterResult(data=parse_json_body(response), supplier_status=response.status_code)
