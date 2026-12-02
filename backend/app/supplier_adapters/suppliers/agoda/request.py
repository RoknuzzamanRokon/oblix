"""How Agoda operations call the supplier, and how Agoda errors become OBLIX errors."""

from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.base.xml_body import parse_xml_body
from app.supplier_adapters.suppliers.agoda.auth import authorization_header, feed_params

# Agoda sends gzip whether asked or not; asking keeps it explicit.
_ENCODING = {"Accept-Encoding": "gzip"}
_SCALARS = (str, int, float, bool)

# errorMessage.id on a 401 from the Lite API (agoda_rate.py and a live check). Matched
# exactly; Agoda's own text is not passed on for them.
_API_AUTH_ERRORS = {
    "101": "Agoda does not recognise the site ID.",
    "102": "Agoda does not recognise the API key.",
    "108": "Agoda rejected the site ID and API key: they do not match, or one is missing.",
}


def query_params(payload: dict[str, Any]) -> dict[str, Any]:
    """A GET payload becomes query parameters, so every value must be flat."""
    for key, value in payload.items():
        items = value if isinstance(value, list) else [value]
        if not all(isinstance(item, _SCALARS) for item in items):
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                f"Parameter '{key}' must be a string, number, boolean or a list of them.",
            )
    return payload


def _api_error_id(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return ""
    error = body.get("errorMessage") if isinstance(body, dict) else None
    ident = error.get("id") if isinstance(error, dict) else None
    return str(ident) if ident is not None else ""


def check_api_response(response: httpx.Response) -> None:
    status = response.status_code
    if status in (401, 403):
        raise SupplierAuthError(
            _API_AUTH_ERRORS.get(
                _api_error_id(response), f"Agoda rejected the credentials (HTTP {status})."
            )
        )
    if status == 429:
        raise SupplierApiError("Agoda rate limit exceeded.", supplier_status=429)
    check_response(response)


def check_api_answered(response: httpx.Response) -> None:
    """For the connection test: the Lite API itself answered and took the credentials.
    A 200, or a 400 carrying Agoda's errorMessage, both mean that. Anything else (a 404
    from a wrong base URL, say) is a failure."""
    status = response.status_code
    if status in (401, 403, 429):
        check_api_response(response)
    if status == 200 or (status == 400 and _api_error_id(response)):
        return
    raise SupplierApiError(
        "The Agoda availability API did not answer. Check the connection's base URL: "
        "https://affiliateapi7643.agoda.com.",
        supplier_status=status,
    )


async def send_api(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    payload: dict[str, Any],
    *,
    idempotent: bool,
) -> httpx.Response:
    """POST a JSON body to the Lite API; returns the response unchecked."""
    headers = {**_ENCODING, **authorization_header(connection.secrets)}
    return await http.request("POST", url, headers=headers, json=payload, idempotent=idempotent)


async def call_api(
    connection: ResolvedConnection, http: SupplierHttp, url: str, payload: dict[str, Any]
) -> AdapterResult:
    response = await send_api(connection, http, url, payload, idempotent=True)
    check_api_response(response)
    return AdapterResult(data=parse_json_body(response), supplier_status=response.status_code)


def _feed_body(response: httpx.Response) -> Any:
    if "json" in response.headers.get("content-type", ""):
        return parse_json_body(response)
    return parse_xml_body(response)


def _feed_error(data: Any) -> dict[str, Any] | None:
    """The feed reports problems in an <error> element under the root."""
    root = next(iter(data.values()), None) if isinstance(data, dict) else None
    error = root.get("error") if isinstance(root, dict) else None
    return error if isinstance(error, dict) else None


async def call_feed(
    connection: ResolvedConnection, http: SupplierHttp, url: str, params: dict[str, Any]
) -> AdapterResult:
    query = {**query_params(params), **feed_params(connection.secrets)}
    response = await http.request("GET", url, headers=_ENCODING, params=query, idempotent=True)
    if response.status_code in (401, 403):
        raise SupplierAuthError("Agoda rejected the site ID or API key for the content feed.")
    if response.status_code == 429:
        raise SupplierApiError("Agoda rate limit exceeded.", supplier_status=429)
    check_response(response)
    data = _feed_body(response)
    error = _feed_error(data)
    if error is not None:
        code = str(error.get("code") or "")
        if code in ("401", "403"):
            raise SupplierAuthError(
                "Agoda rejected the site ID or API key for the content feed.", supplier_code=code
            )
        raise SupplierApiError(
            "The Agoda content feed returned an error.",
            supplier_status=int(code) if code.isdigit() else response.status_code,
            supplier_code=code,
            supplier_message=error.get("message"),
        )
    return AdapterResult(data=data, supplier_status=response.status_code)
