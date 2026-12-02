"""How DidaTravel operations call its two APIs, and how their errors become OBLIX errors.

Rate API (availability): POST JSON with "?$format=json" (without it Dida reads the body
as XML and answers <Error><Code>-2</Code>). OBLIX adds "Header" (ClientID, LicenseKey) to
the client's body. Errors come with HTTP 200 as {"Error": {"Code": "..", "Message":
".."}}:

- 2017 ("No Client Auth found for ClientID ..", "Invalid LicenseKey .."): authentication
  failed.
- Any other code goes back to the client as it is (2005 no available room, 2003
  incorrect date, 2021 more than 50 hotels, -2 invalid request parameter).

Static content API (content): POST JSON with HTTP Basic. HTTP 401 ({"code": "1",
"messages": ["Invalid authorization (1)."]}): authentication failed.

HTTP 429: rate limit; other HTTP errors: supplier error with that status.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.didahotel.auth import (
    HEADER_KEY,
    rate_header,
    static_authorization,
)

RATE_PARAMS = {"$format": "json"}
WRONG_LOGIN = "2017"
HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}


def rate_error_code(data: Any) -> str | None:
    error = data.get("Error") if isinstance(data, dict) else None
    if not isinstance(error, dict):
        return None
    return str(error.get("Code") or "").strip()


def _check(response: httpx.Response, auth_message: str) -> None:
    if response.status_code in (401, 403):
        raise SupplierAuthError(auth_message)
    if response.status_code == 429:
        raise SupplierApiError("DidaTravel rate limit exceeded.", supplier_status=429)
    check_response(response)


async def rate_call(
    connection: ResolvedConnection, http: SupplierHttp, url: str, payload: dict[str, Any]
) -> AdapterResult:
    if HEADER_KEY in payload:
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            f'Do not send "{HEADER_KEY}": OBLIX adds the ClientID and LicenseKey.',
        )
    response = await http.request(
        "POST",
        url,
        headers=HEADERS,
        params=RATE_PARAMS,
        json={HEADER_KEY: rate_header(connection.secrets), **payload},
        idempotent=True,
    )
    _check(response, "DidaTravel rejected the client ID or license key.")
    data = parse_json_body(response)
    if rate_error_code(data) == WRONG_LOGIN:
        raise SupplierAuthError(
            "DidaTravel rejected the client ID or license key (2017).", supplier_code=WRONG_LOGIN
        )
    return AdapterResult(data=data, supplier_status=response.status_code)


async def static_call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    defaults: dict[str, Any],
    payload: dict[str, Any],
) -> AdapterResult:
    response = await http.request(
        "POST",
        url,
        headers={**HEADERS, **static_authorization(connection.secrets)},
        json={**defaults, **payload},
        idempotent=True,
    )
    _check(response, "DidaTravel's static content API rejected the static username or password.")
    return AdapterResult(data=parse_json_body(response), supplier_status=response.status_code)
