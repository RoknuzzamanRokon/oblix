"""How TBO operations call the Hotel API, and how its errors become OBLIX errors.

Every call is a JSON POST with HTTP Basic auth (OBLIX's built-in `basic` strategy adds
it). The client sends TBO's own body; OBLIX adds the service's defaults the client did
not send and returns TBO's JSON as it is.

TBO answers HTTP 200 also for errors, with Status.Code:

- 200 OK; 201 "No Available rooms for given criteria" goes back as it is.
- 401 "Access Credentials is incorrect" or "Request blocked: IP not whitelisted": an
  OBLIX authentication failure that says which one.
- 402 "Due to outstanding invoices, agency is blocked.": a supplier error; TBO has to
  unblock the account.
- Any other code goes back to the client as it is, because it is about the request.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp

_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}

AUTH_FAILED = 401
ACCOUNT_BLOCKED = 402


def status(data: Any) -> tuple[int | None, str]:
    """TBO's (Status.Code, Status.Description)."""
    block = data.get("Status") if isinstance(data, dict) else None
    if not isinstance(block, dict):
        return None, ""
    code = block.get("Code")
    try:
        number = int(code) if code is not None else None
    except (TypeError, ValueError):
        number = None
    return number, str(block.get("Description") or "")


def _auth_error(description: str, supplier_code: str | None = None) -> SupplierAuthError:
    if "whitelist" in description.casefold():
        return SupplierAuthError(
            "TBO blocked the request: this server's IP address is not whitelisted at TBO.",
            supplier_code=supplier_code,
        )
    return SupplierAuthError("TBO rejected the user name or password.", supplier_code=supplier_code)


def check(response: httpx.Response) -> None:
    if response.status_code == 401:
        raise _auth_error("")
    if response.status_code == 429:
        raise SupplierApiError("TBO rate limit exceeded.", supplier_status=429)
    check_response(response)


async def post(
    http: SupplierHttp, url: str, defaults: dict[str, Any], payload: dict[str, Any]
) -> AdapterResult:
    response = await http.request(
        "POST", url, headers=_HEADERS, json={**defaults, **payload}, idempotent=True
    )
    check(response)
    data = parse_json_body(response)
    code, description = status(data)
    if code == AUTH_FAILED:
        raise _auth_error(description, str(code))
    if code == ACCOUNT_BLOCKED:
        raise SupplierApiError(
            "TBO blocked the account (error 402, outstanding invoices); TBO has to unblock it.",
            supplier_status=response.status_code,
            supplier_code=str(code),
            supplier_message=description,
        )
    return AdapterResult(data=data, supplier_status=response.status_code)
