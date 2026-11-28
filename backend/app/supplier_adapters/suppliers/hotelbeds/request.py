"""The one way Hotelbeds operations call the supplier: signed request, JSON response."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import EndpointConfig, ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.hotelbeds.auth import signature_headers

_QUERY_METHODS = ("GET", "DELETE")
_SCALARS = (str, int, float, bool)
# Both are required by the Hotelbeds API reference.
_FORMAT_HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}


def _query_params(payload: dict[str, Any]) -> dict[str, Any]:
    """A GET payload becomes query parameters, so every value must be flat."""
    for key, value in payload.items():
        items = value if isinstance(value, list) else [value]
        if not all(isinstance(item, _SCALARS) for item in items):
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                f"Parameter '{key}' must be a string, number, boolean or a list of them.",
            )
    return payload


def _error_text(response: httpx.Response) -> str | None:
    try:
        body = response.json()
    except ValueError:
        return None
    error = body.get("error") if isinstance(body, dict) else None
    return error if isinstance(error, str) else None


def _check(response: httpx.Response) -> None:
    """Hotelbeds answers 403 both for a key without access and for a used-up quota; only
    the first is an authentication problem."""
    if response.status_code == 403 and _error_text(response) == "Quota exceeded":
        raise SupplierApiError(
            "The Hotelbeds quota for this API key is used up.", supplier_status=403
        )
    if response.status_code == 429:
        raise SupplierApiError("Hotelbeds rate limit exceeded.", supplier_status=429)
    check_response(response)


async def send(
    connection: ResolvedConnection,
    http: SupplierHttp,
    method: str,
    url: str,
    *,
    json: Any = None,
    params: dict[str, Any] | None = None,
    idempotent: bool,
) -> AdapterResult:
    headers = {**_FORMAT_HEADERS, **signature_headers(connection.secrets)}
    response = await http.request(
        method, url, headers=headers, json=json, params=params, idempotent=idempotent
    )
    _check(response)
    return AdapterResult(data=parse_json_body(response), supplier_status=response.status_code)


async def send_payload(
    connection: ResolvedConnection,
    http: SupplierHttp,
    endpoint: EndpointConfig,
    payload: dict[str, Any],
    *,
    idempotent: bool,
) -> AdapterResult:
    """Send the client's payload unchanged: as query parameters for GET/DELETE, otherwise
    as the JSON body."""
    method = endpoint.http_method.upper()
    if method in _QUERY_METHODS:
        return await send(
            connection,
            http,
            method,
            endpoint.url,
            params=_query_params(payload),
            idempotent=idempotent,
        )
    return await send(connection, http, method, endpoint.url, json=payload, idempotent=idempotent)
