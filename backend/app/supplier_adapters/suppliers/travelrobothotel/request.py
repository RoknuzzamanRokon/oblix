"""Calls to Travelrobot's Hotel.svc with the token in the body, and its error mapping.

Each method takes one JSON object under one name: SearchHotel {"filter": {...}},
GetHotelDetails {"request": {...}}. The client sends exactly that object, in
Travelrobot's own shape, without the token; OBLIX adds the token (and the method's
defaults when they are not sent).

- GE0002 "Invalid token code": OBLIX gets a new token and asks once more, as
  cache-rate-supplier does (GE0002 also came once for a good token). A second GE0002
  means the new token does not work either: authentication failed.
- HTTP 403: Cloudflare refused this server's IP address (not whitelisted).
- Any other error (HasError true: GE0006 no hotel code known or more than 100, GE0021
  invalid date) goes back to the client as it is, so it can see why.
- HTTP 429: rate limit; other HTTP errors: supplier error with that status.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.travelrobothotel.auth import (
    HEADERS,
    TOKENS,
    check_ip,
    error_code,
)

INVALID_TOKEN = "GE0002"


@dataclass(frozen=True)
class Method:
    """How one Hotel.svc method takes its body and its token."""

    wrapper: str  # the one key of the body: "filter" / "request"
    auth_field: str  # where the token goes inside it
    nested_auth: bool  # {"Token": {"TokenCode": t}} rather than {"TokenCode": t}
    defaults: dict[str, Any] = field(default_factory=dict)

    def inner(self, payload: dict[str, Any]) -> dict[str, Any]:
        """The client's object, refused when it is not exactly {wrapper: {...}}."""
        if set(payload) != {self.wrapper} or not isinstance(payload[self.wrapper], dict):
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                f'Send Travelrobot\'s body: {{"{self.wrapper}": {{...}}}} and nothing else.',
            )
        inner = payload[self.wrapper]
        if self.auth_field in inner or "TokenCode" in inner:
            raise OblixError(
                ErrorCode.VALIDATION_ERROR,
                f"Do not send {self.wrapper}.{self.auth_field}: OBLIX adds the token.",
            )
        return dict(inner)

    def body(self, inner: dict[str, Any], token: str) -> dict[str, Any]:
        value: Any = {"TokenCode": token} if self.nested_auth else token
        return {self.wrapper: {**self.defaults, **inner, self.auth_field: value}}


async def call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    method: Method,
    payload: dict[str, Any],
) -> AdapterResult:
    inner = method.inner(payload)
    rejected: str | None = None
    while True:
        token = await TOKENS.token(connection, http, rejected=rejected)
        response = await http.request(
            "POST",
            url,
            headers=HEADERS,
            json=method.body(inner, token),
            idempotent=True,
        )
        status = response.status_code
        data = parse_json_body(response) if status < 300 else None
        if error_code(data) != INVALID_TOKEN:
            break
        if rejected is not None:
            raise SupplierAuthError(
                "Travelrobot refused a new token as well (GE0002).", supplier_code=INVALID_TOKEN
            )
        rejected = token
    check_ip(response)
    if status == 429:
        raise SupplierApiError("Travelrobot rate limit exceeded.", supplier_status=429)
    check_response(response)
    return AdapterResult(data=data, supplier_status=status)
