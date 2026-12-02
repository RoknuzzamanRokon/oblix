"""How Tourmind operations call the supplier, and how Tourmind errors become OBLIX errors.

Tourmind answers HTTP 200 even for errors and puts {"Error": {"ErrorCode", ...}} in the
body. Credential, IP, rate-limit and service errors become OBLIX errors; errors about the
request itself (101 invalid request, 102 invalid parameter) go back to the client as
they are, because the client has to fix its request.

201 (rate limit) is reported as supplier_status 429, 202 / 999 (Tourmind's internal
error) as 503, both retryable, with Tourmind's code in supplier_code.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import (
    RATE_LIMIT_STATUS,
    UNAVAILABLE_STATUS,
    SupplierApiError,
    SupplierAuthError,
)
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.tourmindhotel.auth import http_headers, request_header

_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}


def _error(data: Any) -> tuple[str, str]:
    """Tourmind's (ErrorCode, ErrorMessage); empty strings without an error."""
    error = data.get("Error") if isinstance(data, dict) else None
    if not isinstance(error, dict):
        return "", ""
    code, text = error.get("ErrorCode"), error.get("ErrorMessage")
    return (str(code) if code is not None else ""), (str(text) if text is not None else "")


def check_body(data: Any) -> None:
    code, text = _error(data)
    if code == "105":
        raise SupplierAuthError(
            "Tourmind rejected the agent code, user name or password.", supplier_code=code
        )
    if code == "403":
        raise SupplierAuthError(
            "Tourmind does not allow this server's IP address.", supplier_code=code
        )
    if code == "201":
        raise SupplierApiError(
            "Tourmind rate limit exceeded.",
            supplier_status=RATE_LIMIT_STATUS,
            supplier_code=code,
            supplier_message=text,
        )
    if code in ("202", "999"):
        raise SupplierApiError(
            "Tourmind had an internal error; try again later.",
            supplier_status=UNAVAILABLE_STATUS,
            supplier_code=code,
            supplier_message=text,
        )


async def post(
    connection: ResolvedConnection, http: SupplierHttp, url: str, payload: dict[str, Any]
) -> AdapterResult:
    if "RequestHeader" in payload:
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            "Do not send RequestHeader: OBLIX adds it from the connection's credentials.",
        )
    body = {**payload, "RequestHeader": request_header(connection.secrets)}
    headers = {**_HEADERS, **http_headers(connection.secrets)}
    response: httpx.Response = await http.request(
        "POST", url, headers=headers, json=body, idempotent=True
    )
    check_response(response)
    data = parse_json_body(response)
    check_body(data)
    return AdapterResult(data=data, supplier_status=response.status_code)
