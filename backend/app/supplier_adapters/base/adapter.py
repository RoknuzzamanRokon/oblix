"""Base class for supplier adapters."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from app.core.errors import ErrorCode, OblixError
from app.core.operations import IDEMPOTENT_OPERATIONS, SupplierOperation
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract
from app.supplier_adapters.base.exceptions import (
    SUPPLIER_TEXT_LIMIT,
    SupplierApiError,
    SupplierAuthError,
)
from app.supplier_adapters.base.http import SupplierHttp

MAX_TEXT_BODY = 1_000_000


@dataclass
class AdapterResult:
    data: Any
    supplier_status: int | None = None
    meta: dict[str, Any] = field(default_factory=dict)


def parse_body(response: httpx.Response) -> Any:
    content_type = response.headers.get("content-type", "")
    if "json" in content_type:
        try:
            return response.json()
        except ValueError as exc:
            raise SupplierApiError(
                "The supplier returned invalid JSON.", supplier_status=response.status_code
            ) from exc
    return response.text[:MAX_TEXT_BODY]


def parse_json_body(response: httpx.Response) -> Any:
    """Like parse_body, but a non-JSON body is an error. Real suppliers answer clients in
    JSON only; an adapter for an XML supplier converts the XML before returning it."""
    if "json" not in response.headers.get("content-type", ""):
        raise SupplierApiError(
            "The supplier did not return JSON.", supplier_status=response.status_code
        )
    return parse_body(response)


# Where suppliers put the reason of an error, in the order looked at.
_ERROR_CONTAINERS = ("error", "Error", "errorMessage", "errors", "Errors", "fault", "Fault")
_MESSAGE_KEYS = (
    "message",
    "Message",
    "errorMessage",
    "ErrorMessage",
    "error_description",
    "detail",
    "description",
    "Description",
    "title",
    "messages",
    "error",
    "Error",
    "faultstring",
)
_CODE_KEYS = ("code", "Code", "errorCode", "ErrorCode", "error_code", "id", "type")
_SCRIPT_OR_STYLE = re.compile(r"(?is)<(script|style)\b.*?</\1\s*>")
_TAG = re.compile(r"(?s)<[^>]*>")


def _scalar(value: Any) -> str | None:
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        return str(value).strip() or None
    return None


def _message_of(value: Any) -> str | None:
    """The message of a string, of a list of messages, or of a dict's message field."""
    text = _scalar(value)
    if text is not None:
        return text
    if isinstance(value, list):
        parts = [part for part in (_message_of(item) for item in value[:5]) if part]
        return "; ".join(parts) or None
    if isinstance(value, dict):
        for key in _MESSAGE_KEYS:
            if key in value:
                found = _message_of(value[key])
                if found:
                    return found
    return None


def _code_of(value: Any) -> str | None:
    if isinstance(value, list) and value:
        value = value[0]
    if isinstance(value, dict):
        for key in _CODE_KEYS:
            code = _scalar(value.get(key))
            if code:
                return code
    return None


def _json_reason(body: Any) -> tuple[str | None, str | None]:
    if isinstance(body, list):
        return _code_of(body), _message_of(body)
    if not isinstance(body, dict):
        return None, _scalar(body)
    for key in _ERROR_CONTAINERS:
        container = body.get(key)
        if container:
            message = _message_of(container)
            if message:
                return _code_of(container) or _code_of(body), message
    return _code_of(body), _message_of(body)


def _plain_text(text: str) -> str:
    """Markup (an XML or HTML error page) reduced to its words."""
    text = _SCRIPT_OR_STYLE.sub(" ", text)
    return html.unescape(_TAG.sub(" ", text))


def supplier_reason(response: httpx.Response) -> tuple[str | None, str | None]:
    """(code, message) a supplier gave with an error response, shortened to what
    SupplierApiError keeps. The message may still hold the connection's secrets: the
    executor removes them before the error leaves OBLIX."""
    try:
        text = response.text[: SUPPLIER_TEXT_LIMIT * 20]
    except (UnicodeDecodeError, LookupError):
        return None, None
    code: str | None = None
    message: str | None = None
    if "json" in response.headers.get("content-type", "") or text.lstrip()[:1] in ("{", "["):
        try:
            body = response.json()
        except ValueError:
            message = _plain_text(text)
        else:
            # Only the fields that hold a reason: never the rest of a JSON body, which
            # may echo the request (Rapid repeats the API key in `fields`).
            code, message = _json_reason(body)
    else:
        message = _plain_text(text)
    if message is None:
        return code, None
    message = " ".join(message.split())[:SUPPLIER_TEXT_LIMIT] or None
    return code, message


def http_error(
    response: httpx.Response, message: str = "The supplier returned an error."
) -> SupplierApiError:
    """A supplier error for an HTTP error status, with the supplier's own code and a
    short excerpt of its reason."""
    code, reason = supplier_reason(response)
    return SupplierApiError(
        message,
        supplier_status=response.status_code,
        supplier_code=code,
        supplier_message=reason,
    )


def check_response(response: httpx.Response) -> None:
    """Map supplier HTTP failures to OBLIX errors. A failure carries the supplier's
    status, its own error code and a short excerpt of its reason (never the whole
    body)."""
    status = response.status_code
    if status in (401, 403):
        raise SupplierAuthError(supplier_status=status)
    if status >= 300:  # redirects are not followed; treat as an error
        raise http_error(response)


class SupplierAdapter:
    """One reusable implementation per supplier. Client-specific settings arrive in
    `connection` at call time; adapters keep no per-client state."""

    contract: ClassVar[AdapterContract]

    async def execute(
        self,
        operation: SupplierOperation,
        connection: ResolvedConnection,
        payload: dict[str, Any],
        http: SupplierHttp,
    ) -> AdapterResult:
        if not self.contract.supports(operation):
            raise OblixError(
                ErrorCode.OPERATION_NOT_SUPPORTED,
                f"Operation '{operation}' is not supported by this supplier.",
            )
        handler = getattr(self, f"op_{operation.value}", None)
        if handler is None:
            return await self.passthrough(operation, connection, payload, http)
        result: AdapterResult = await handler(connection, payload, http)
        return result

    async def passthrough(
        self,
        operation: SupplierOperation,
        connection: ResolvedConnection,
        payload: dict[str, Any],
        http: SupplierHttp,
    ) -> AdapterResult:
        """Default: send the payload to the configured endpoint and return the body."""
        endpoint = connection.endpoint(operation)
        method = endpoint.http_method.upper()
        response = await http.request(
            method,
            endpoint.url,
            json=payload if method not in ("GET", "DELETE") else None,
            params=payload if method in ("GET", "DELETE") else None,
            idempotent=operation in IDEMPOTENT_OPERATIONS,
        )
        check_response(response)
        return AdapterResult(data=parse_body(response), supplier_status=response.status_code)

    async def test_connection(self, connection: ResolvedConnection, http: SupplierHttp) -> str:
        """Lightweight check used by admin connection tests. Override per supplier."""
        raise OblixError(
            ErrorCode.OPERATION_NOT_SUPPORTED,
            "This supplier adapter does not implement a connection test.",
        )
