"""Base class for supplier adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, ClassVar

import httpx

from app.core.errors import ErrorCode, OblixError
from app.core.operations import IDEMPOTENT_OPERATIONS, SupplierOperation
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AdapterContract
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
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


def check_response(response: httpx.Response) -> None:
    """Map supplier HTTP failures to safe OBLIX errors (no supplier body is echoed)."""
    status = response.status_code
    if status in (401, 403):
        raise SupplierAuthError()
    if status >= 300:  # redirects are not followed; treat as an error
        raise SupplierApiError(supplier_status=status)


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
