"""How Stuba operations call TravelgateX, and how its errors become OBLIX errors.

Every call is a GraphQL POST: {"query": ..., "variables": ...}. **OBLIX owns the query**
of each operation; the client sends only the GraphQL variables, in TravelgateX's own
shape. So a client cannot run another query or a mutation (a booking) with the
connection's key, and cannot reach another access than the connection's: OBLIX sets the
access, client and context, and refuses them from the client.

Errors:

- HTTP 401 / 403 ("Unauthorized", "Authorization not allowed"): the API key.
- HTTP 480: the request does not fit TravelgateX's schema, e.g. "variable.criteriaSearch
  .checkIn must be defined", "variable.criteriaSearch.foo unknown field" or a query field
  the host does not know. HTTP 422 "GraphQL operation is not available in this schema":
  the operation went to the wrong host (the search host has no `hotels`). Both are a
  supplier error carrying TravelgateX's message, so the client can see what to fix.
- HTTP 429: rate limit; other HTTP errors: supplier error with that status.
- HTTP 200 with GraphQL `errors` (e.g. "Internal Server Error" for a checkIn that is
  not a date): the answer goes back to the client as it is.
- Errors inside the search (`search.errors`): ACCESS_ERROR ("No valid accesses found",
  the key cannot use the access) is an authentication failure; any other code goes back
  as it is (ALL_PROCESSES_FAILED: Stuba overloaded or no hotel code known).
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.stuba_tgx.auth import authorization_header

_HEADERS = {
    "Accept": "application/json",
    "Accept-Encoding": "gzip",
    "TGX-Content-Type": "graphqlx/json",
}
# 480: the query or variables do not fit the schema; 422: the operation is not on this host.
REFUSED_STATUSES = (422, 480)
REFUSED_TEXT_LIMIT = 500


def invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def variables_object(payload: dict[str, Any], allowed: tuple[str, ...]) -> None:
    """Refuse a payload that is not GraphQL variables of this operation."""
    if "query" in payload:
        raise invalid("Send only the GraphQL variables: OBLIX sends the query.")
    unknown = sorted(set(payload) - set(allowed))
    if unknown:
        raise invalid(f"Unknown variable(s): {', '.join(unknown)}. Allowed: {', '.join(allowed)}.")


def object_variable(payload: dict[str, Any], key: str, refused: str) -> dict[str, Any]:
    """payload[key] as a dict ({} when not sent), without the field OBLIX sets."""
    value = payload.get(key, {})
    if not isinstance(value, dict):
        raise invalid(f"'{key}' must be an object.")
    if refused in value:
        raise invalid(f"Do not send {key}.{refused}: OBLIX sets it from the connection's settings.")
    return dict(value)


def check(response: httpx.Response) -> None:
    status = response.status_code
    if status in (401, 403):
        raise SupplierAuthError("TravelgateX rejected the API key.")
    if status in REFUSED_STATUSES:
        text = refused_text(response)
        raise SupplierApiError(
            f"TravelgateX refused the request: {text}",
            supplier_status=status,
            supplier_message=text,
        )
    if status == 429:
        raise SupplierApiError("TravelgateX rate limit exceeded.", supplier_status=429)
    check_response(response)


def refused_text(response: httpx.Response) -> str:
    """The GraphQL error messages of a refused request, else the start of its text."""
    try:
        text = graphql_error_text(response.json())
    except ValueError:
        text = None
    return (text or response.text.strip() or "no reason given")[:REFUSED_TEXT_LIMIT]


async def graphql(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    query: str,
    variables: dict[str, Any],
) -> tuple[Any, int]:
    """POST the query; returns (the JSON answer, HTTP status) after the HTTP checks."""
    response = await http.request(
        "POST",
        url,
        headers={**_HEADERS, **authorization_header(connection.secrets)},
        json={"query": query, "variables": variables},
        idempotent=True,
    )
    check(response)
    return parse_json_body(response), response.status_code


def graphql_error_text(data: Any) -> str | None:
    """The messages of top-level GraphQL errors, or None."""
    errors = data.get("errors") if isinstance(data, dict) else None
    if not errors or not isinstance(errors, list):
        return None
    return "; ".join(
        str(error.get("message")) if isinstance(error, dict) else str(error) for error in errors
    )
