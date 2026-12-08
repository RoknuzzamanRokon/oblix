"""How eLong operations call its one endpoint, and how eLong's errors become OBLIX errors.

Every eLong method is the same signed GET on `{base}/rest` (auth.py); the method's own
request travels in the `data` parameter, as a JSON string:

    {"Version": "1.62", "Local": "en_US", "Request": {...}}

The client sends that object. "Request" is required, in eLong's own shape; "Version"
and "Local" are optional and default to the values above (1.62 is the version eLong
recommends at least; raw_content_create's scripts send 1.1). Nothing else is accepted:
OBLIX adds the account, method, timestamp and signature.

eLong refuses a call without compression (A101010020): OBLIX always asks for gzip.

eLong answers HTTP 200 for its own errors, with the code and its reason in one string:
{"Code": "A101010011|<reason, in Chinese>", "Guid": ".."}. "0" is success.

- A101010010 / A101010011 / A101010015 (login failed, wrong signature, wrong app key):
  authentication failed.
- A101010012 / A101010013 (IP address not bound, access restricted): authentication
  failed, the OBLIX server's IP address is not whitelisted.
- A201010001 (calls too frequent): rate limit (429), retryable.
- H100999 (search error), A204010001 (timeout or system error), A203010201 (timeout),
  A101010014 (eLong's Redis down): eLong's own trouble (503), retryable. eLong asks for
  1-2 retries, not more, and fewer hotels for H100999.
- Except H100999 "... Hotel information is empty!": a hotel eLong has no data for, the
  same answer every time (11965081, 2026-12-08). It goes back to the client as it is:
  no rates for that hotel, asking again does not help.
- Any other code (H000005 no arrival date, H011002 unknown hotel ...) goes back to the
  client as it is: the request has to change.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import (
    RATE_LIMIT_STATUS,
    UNAVAILABLE_STATUS,
    SupplierApiError,
    SupplierAuthError,
)
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.elonghotel.auth import signed_params

DEFAULT_VERSION = "1.62"
DEFAULT_LOCAL = "en_US"
HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}
SUCCESS = "0"

AUTH_CODES = frozenset({"A101010010", "A101010011", "A101010015"})
IP_CODES = frozenset({"A101010012", "A101010013"})
RATE_LIMIT_CODES = frozenset({"A201010001"})
SEARCH_ERROR = "H100999"
UNAVAILABLE_CODES = frozenset({SEARCH_ERROR, "A204010001", "A203010201", "A101010014"})
# In an H100999 reason: eLong has no data for the hotel (not trouble, not retryable).
NO_HOTEL_DATA = "hotel information is empty"

_DATA_KEYS = frozenset({"Request", "Version", "Local"})


@dataclass(frozen=True)
class Method:
    """One eLong method: its name, the Request fields it cannot work without, and the
    Request values OBLIX adds when the client does not send them."""

    name: str
    required: tuple[str, ...] = ()
    defaults: dict[str, Any] = field(default_factory=dict)

    def data(self, payload: dict[str, Any]) -> str:
        """The `data` parameter for the client's payload; refused before any call when
        the payload is not {"Request": {...}} (plus Version / Local) or lacks a field."""
        request = payload.get("Request")
        if not set(payload) <= _DATA_KEYS or not isinstance(request, dict):
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                'Send eLong\'s data object: {"Request": {...}}, optionally with "Version" '
                'and "Local". OBLIX adds the account, method, timestamp and signature.',
            )
        missing = [key for key in self.required if request.get(key) in (None, "", [])]
        if missing:
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                f"{self.name} needs Request.{', Request.'.join(missing)}.",
            )
        data = {
            "Version": payload.get("Version", DEFAULT_VERSION),
            "Local": payload.get("Local", DEFAULT_LOCAL),
            "Request": {**self.defaults, **request},
        }
        return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def error(body: Any) -> tuple[str, str]:
    """eLong's (code, reason) from "Code": "H000005|reason"; ("0", "") on success."""
    raw = str(body.get("Code", "")).strip() if isinstance(body, dict) else ""
    code, _, reason = raw.partition("|")
    return code.strip(), reason.strip()


def check_body(body: dict[str, Any]) -> None:
    code, reason = error(body)
    if code in AUTH_CODES:
        raise SupplierAuthError(
            "eLong rejected the user, app key or secret.",
            supplier_code=code,
            supplier_message=reason,
        )
    if code in IP_CODES:
        raise SupplierAuthError(
            "eLong does not let this server's IP address in: eLong must whitelist the "
            "OBLIX server's IP address for this account.",
            supplier_code=code,
            supplier_message=reason,
        )
    if code in RATE_LIMIT_CODES:
        raise SupplierApiError(
            "eLong rate limit exceeded (calls too frequent).",
            supplier_status=RATE_LIMIT_STATUS,
            supplier_code=code,
            supplier_message=reason,
        )
    if code == SEARCH_ERROR and NO_HOTEL_DATA in reason.lower():
        return
    if code in UNAVAILABLE_CODES:
        raise SupplierApiError(
            "eLong had an internal error or timed out; try again later (for H100999 "
            "with several hotels, send fewer).",
            supplier_status=UNAVAILABLE_STATUS,
            supplier_code=code,
            supplier_message=reason,
        )


def _json(response: httpx.Response) -> dict[str, Any]:
    """eLong's JSON answer, whatever its content type (its error answers are not always
    labelled JSON)."""
    try:
        body = json.loads(response.content)
    except ValueError as exc:
        raise SupplierApiError(
            "eLong did not return JSON.", supplier_status=response.status_code
        ) from exc
    if not isinstance(body, dict):
        raise SupplierApiError(
            "eLong returned an unexpected answer.", supplier_status=response.status_code
        )
    return body


async def call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    method: Method,
    payload: dict[str, Any],
) -> AdapterResult:
    data = method.data(payload)
    response = await http.request(
        "GET",
        url,
        headers=HEADERS,
        params=signed_params(connection.secrets, method.name, data),
        idempotent=True,
    )
    check_response(response)
    body = _json(response)
    check_body(body)
    return AdapterResult(data=body, supplier_status=response.status_code)
