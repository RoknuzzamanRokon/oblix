"""Calls to eBookingCenter's API with a Bearer token, and its error mapping.

A 401 means the token was refused: OBLIX gets a new one and tries once more, as
cache-rate-supplier does. A second 401 means the credentials no longer work.
"""

from __future__ import annotations

from typing import Any

from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.ebookinghotel.auth import TOKENS

_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}


async def post(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    payload: dict[str, Any],
    *,
    scope: str,
) -> AdapterResult:
    rejected: str | None = None
    while True:
        token = await TOKENS.token(connection, http, scope, rejected=rejected)
        response = await http.request(
            "POST",
            url,
            headers={**_HEADERS, "Authorization": f"Bearer {token}"},
            json=payload,
            idempotent=True,
        )
        if response.status_code != 401 or rejected is not None:
            break
        rejected = token
    status = response.status_code
    if status == 401:
        raise SupplierAuthError("eBookingCenter refused a new token as well.")
    if status == 403:
        raise SupplierAuthError(f"The eBookingCenter account may not use this API (scope {scope}).")
    if status == 429:
        raise SupplierApiError("eBookingCenter rate limit exceeded.", supplier_status=429)
    check_response(response)
    return AdapterResult(data=parse_json_body(response), supplier_status=status)
