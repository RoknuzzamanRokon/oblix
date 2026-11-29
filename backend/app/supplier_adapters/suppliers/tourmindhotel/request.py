"""How Tourmind operations call the supplier, and how Tourmind errors become OBLIX errors.

Tourmind answers HTTP 200 even for errors and puts {"Error": {"ErrorCode", ...}} in the
body. Credential, IP, rate-limit and service errors become OBLIX errors; errors about the
request itself (101 invalid request, 102 invalid parameter) go back to the client as
they are, because the client has to fix its request.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.tourmindhotel.auth import http_headers, request_header

_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}


def _error_code(data: Any) -> str:
    error = data.get("Error") if isinstance(data, dict) else None
    code = error.get("ErrorCode") if isinstance(error, dict) else None
    return str(code) if code is not None else ""


def check_body(data: Any) -> None:
    code = _error_code(data)
    if code == "105":
        raise SupplierAuthError("Tourmind rejected the agent code, user name or password.")
    if code == "403":
        raise SupplierAuthError("Tourmind does not allow this server's IP address.")
    if code == "201":
        raise SupplierApiError("Tourmind rate limit exceeded.")
    if code in ("202", "999"):
        raise SupplierApiError("Tourmind had an internal error; try again later.")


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
