"""Calls to Paximum with a Bearer token, and its error mapping.

Paximum answers HTTP 200 for its own errors: {"header": {"success": false, "messages":
[{"code": "..", "message": ".."}]}}.

- TokenRequired ("Token Required !", also for an expired or unknown token) or HTTP 401:
  OBLIX gets a new token and asks once more, as cache-rate-supplier does. A second
  refusal means the new token does not work either: authentication failed.
- Any other message (PriceNotFound: none of the hotels has a price;
  NotSupportedPriceSearchCurrency, which comes and goes for the same search) goes back
  to the client as it is, with success false, so it can see why.
- HTTP 429: rate limit; other HTTP errors: supplier error with that status.
"""

from __future__ import annotations

from typing import Any

from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.paximumhotel.auth import HEADERS, TOKENS, message_codes

TOKEN_REQUIRED = "TokenRequired"


def _token_refused(status: int, data: Any) -> bool:
    return status == 401 or TOKEN_REQUIRED in message_codes(data)


async def post(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    defaults: dict[str, Any],
    payload: dict[str, Any],
) -> AdapterResult:
    body = {**defaults, **payload}
    rejected: str | None = None
    while True:
        token = await TOKENS.token(connection, http, rejected=rejected)
        response = await http.request(
            "POST",
            url,
            headers={**HEADERS, "Authorization": f"Bearer {token}"},
            json=body,
            idempotent=True,
        )
        status = response.status_code
        data = parse_json_body(response) if status < 300 else None
        if not _token_refused(status, data):
            break
        if rejected is not None:
            raise SupplierAuthError("Paximum refused a new token as well.")
        rejected = token
    if status == 429:
        raise SupplierApiError("Paximum rate limit exceeded.", supplier_status=429)
    check_response(response)
    return AdapterResult(data=data, supplier_status=status)
