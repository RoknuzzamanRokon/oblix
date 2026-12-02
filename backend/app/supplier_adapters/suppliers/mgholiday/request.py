"""How MG Holiday operations call the Jarvis API, and how its errors become OBLIX errors.

Every call is a JSON POST. The client sends MG's own body without "Login"; OBLIX adds the
service's defaults the client did not send and "Login", and returns MG's JSON as it is.
Without `Accept: application/json` MG answers XML, so OBLIX always sends it.

MG answers HTTP 200 also for errors: {"status": false, "errorCode": "JRVXML...",
"errorMessage": "..."}.

- JRVXML003 "Authenticated Failed": MG now and then refuses a login that works
  (cache-rate-supplier saw it after hundreds of good searches), so OBLIX asks once more
  before it reports an authentication failure.
- JRVXML210 "Credit Balance is not available": no search works for the account; a
  supplier error that names it.
- Any other code goes back to the client as it is, because it is about the client's
  request: JRVXML060 no data matching (no rates), JRVXML090 hotels not in that city,
  JRVXML007 invalid request format or too many hotels, JRVXML157 bad DetailLevel.
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.mgholiday.auth import LOGIN_KEY, login

_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}

AUTH_FAILED = "JRVXML003"
NO_CREDIT = "JRVXML210"
LOGIN_RETRY_WAIT = 2.0  # seconds before asking again after a refused login


def error_code(data: Any) -> str | None:
    """MG's errorCode when the answer says status false, else None."""
    if isinstance(data, dict) and data.get("status") is False:
        return str(data.get("errorCode") or "")
    return None


def check(response: httpx.Response) -> None:
    if response.status_code == 429:
        raise SupplierApiError("MG Holiday rate limit exceeded.", supplier_status=429)
    check_response(response)


def body(
    connection: ResolvedConnection, defaults: dict[str, Any], payload: dict[str, Any]
) -> dict[str, Any]:
    if LOGIN_KEY in payload:
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            "Do not send Login: OBLIX adds it from the connection's credentials.",
        )
    return {**defaults, **payload, LOGIN_KEY: login(connection.secrets)}


async def post(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    defaults: dict[str, Any],
    payload: dict[str, Any],
) -> AdapterResult:
    request_body = body(connection, defaults, payload)
    for attempt in (1, 2):
        response = await http.request(
            "POST", url, headers=_HEADERS, json=request_body, idempotent=True
        )
        check(response)
        data = parse_json_body(response)
        code = error_code(data)
        if code != AUTH_FAILED:
            break
        if attempt == 1:
            await asyncio.sleep(LOGIN_RETRY_WAIT)
    if code == AUTH_FAILED:
        raise SupplierAuthError(
            "MG Holiday rejected the agency code, user name or password (asked twice).",
            supplier_code=code,
        )
    if code == NO_CREDIT:
        raise SupplierApiError(
            "MG Holiday says the account has no credit balance (JRVXML210); MG has to "
            "fix the account.",
            supplier_status=response.status_code,
            supplier_code=code,
            supplier_message=data.get("errorMessage"),
        )
    return AdapterResult(data=data, supplier_status=response.status_code)
