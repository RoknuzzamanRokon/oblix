"""How Oryx (TassPro) operations call its API, and how its errors become OBLIX errors.

Every call is a POST of JSON with the account's key in the `ApiKey` header (not in the
PDF; formatting_api's fetch_oryxhotel_raw sends it, and the live checks of 2026-12-20
confirmed it). No token, no login call.

TassPro answers HTTP 200 for its own errors, and in two shapes (live, 2026-12-20). The
answers are camelCase, although the PDF shows PascalCase names: OBLIX reads either.

- Static content (hotel-Info): {"isSuccess", "statusCode", "exceptionMessage", ...}.
  statusCode 401 "Invalid apikey exception! ...": authentication failed. statusCode 404
  "No results found! ...": a hotel TassPro has no data for, returned as it is.
- Search and RoomDetails: {"errorInfo": {"code", "description"}, ...}, errorInfo null on
  success. "Unauthorized Access or invalid connection! ..." (code null) for a wrong key:
  authentication failed. Any other errorInfo is about the request (err-validate-htlsrch-06
  check-in before today, 714 "Rooms cannot be null.") and goes back as it is.

A server that Global Innovations has not whitelisted gets no answer at all: the
connection times out (SUPPLIER_TIMEOUT), it is not refused (live from a PC, 2026-12-20).
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.supplier_adapters.base.adapter import AdapterResult, check_response
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import (
    RATE_LIMIT_STATUS,
    RETRYABLE_STATUSES,
    SupplierApiError,
    SupplierAuthError,
)
from app.supplier_adapters.base.http import SupplierHttp

# Credential key stored per connection (dashboard > connection > Credentials).
API_KEY = "api_key"

HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}
WRONG_KEY_MESSAGE = "TassPro rejected the API key."
# Start of errorInfo.description for a wrong key in Search and RoomDetails.
UNAUTHORIZED = "unauthorized access"


def field(body: Any, name: str) -> Any:
    """body[name], the name matched without case: TassPro answers camelCase, its PDF shows
    PascalCase."""
    if not isinstance(body, dict):
        return None
    if name in body:
        return body[name]
    lower = name.lower()
    return next((value for key, value in body.items() if key.lower() == lower), None)


def _status(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def check_body(body: dict[str, Any]) -> None:
    """Raise for the TassPro answers that are not about the request; return for the rest
    (the client gets those as they are)."""
    if field(body, "isSuccess") is False:
        status = _status(field(body, "statusCode"))
        message = field(body, "exceptionMessage")
        if status in (401, 403):
            raise SupplierAuthError(
                WRONG_KEY_MESSAGE, supplier_code=status, supplier_message=message
            )
        if status in RETRYABLE_STATUSES:
            raise SupplierApiError(
                "TassPro had an internal error or is busy; try again later."
                if status != RATE_LIMIT_STATUS
                else "TassPro rate limit exceeded.",
                supplier_status=status,
                supplier_code=status,
                supplier_message=message,
            )
    error = field(body, "errorInfo")
    if isinstance(error, dict):
        description = str(field(error, "description") or "")
        if description.strip().lower().startswith(UNAUTHORIZED):
            raise SupplierAuthError(
                WRONG_KEY_MESSAGE,
                supplier_code=field(error, "code"),
                supplier_message=description,
            )


def _json(response: httpx.Response) -> dict[str, Any]:
    """TassPro's JSON answer, whatever its content type."""
    try:
        body = json.loads(response.content)
    except ValueError as exc:
        raise SupplierApiError(
            "TassPro did not return JSON.", supplier_status=response.status_code
        ) from exc
    if not isinstance(body, dict):
        raise SupplierApiError(
            "TassPro returned an unexpected answer.", supplier_status=response.status_code
        )
    return body


async def call(
    connection: ResolvedConnection, http: SupplierHttp, url: str, body: dict[str, Any]
) -> AdapterResult:
    """POST `body` to `url` with the connection's API key; TassPro's answer, checked."""
    response = await http.request(
        "POST",
        url,
        headers={**HEADERS, "ApiKey": connection.secrets[API_KEY].strip()},
        json=body,
        idempotent=True,
    )
    check_response(response)
    data = _json(response)
    check_body(data)
    return AdapterResult(data=data, supplier_status=response.status_code)
