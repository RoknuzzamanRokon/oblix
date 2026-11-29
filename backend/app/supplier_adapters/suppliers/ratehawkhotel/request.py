"""How RateHawk operations call the supplier, and how its errors become OBLIX errors.

Authentication is HTTP Basic (key ID and API key as username and password), added to
every request by OBLIX's built-in `basic` strategy, so nothing here touches credentials.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp

_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}


def _error_text(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("error") if isinstance(body, dict) else None
    return error if isinstance(error, str) else ""


def check(response: httpx.Response) -> None:
    status = response.status_code
    if status == 401:
        if _error_text(response) == "incorrect_credentials":
            raise SupplierAuthError("RateHawk rejected the key ID and API key.")
        raise SupplierAuthError(f"RateHawk rejected the credentials (HTTP {status}).")
    if status == 403:
        raise SupplierAuthError(
            "RateHawk refused access (HTTP 403): the key may not be allowed to use this "
            "endpoint, or this server's IP is not allowed."
        )
    if status == 429:
        raise SupplierApiError("RateHawk rate limit exceeded.", supplier_status=429)
    check_response(response)


def without_debug(data: Any) -> Any:
    """RateHawk adds a `debug` block to every answer: OBLIX's own request echoed back,
    the RateHawk key ID and the server's IP address. None of that is for client apps."""
    if isinstance(data, dict) and "debug" in data:
        return {key: value for key, value in data.items() if key != "debug"}
    return data


async def post(
    connection: ResolvedConnection, http: SupplierHttp, url: str, payload: dict[str, Any]
) -> AdapterResult:
    response = await http.request("POST", url, headers=_HEADERS, json=payload, idempotent=True)
    check(response)
    return AdapterResult(
        data=without_debug(parse_json_body(response)), supplier_status=response.status_code
    )


async def get_json(http: SupplierHttp, url: str) -> Any:
    response = await http.request("GET", url, headers=_HEADERS, idempotent=True)
    check(response)
    return parse_json_body(response)
