"""Adapter errors. Messages must be safe to return to API callers (no secrets, no raw
supplier payloads)."""

from __future__ import annotations

from app.core.errors import ErrorCode, OblixError


class SupplierAuthError(OblixError):
    def __init__(self, message: str = "The supplier rejected OBLIX authentication.") -> None:
        super().__init__(ErrorCode.SUPPLIER_AUTH_FAILED, message)


class SupplierTimeoutError(OblixError):
    def __init__(self, message: str = "The supplier did not respond in time.") -> None:
        super().__init__(ErrorCode.SUPPLIER_TIMEOUT, message)


class SupplierApiError(OblixError):
    def __init__(
        self,
        message: str = "The supplier returned an error.",
        *,
        supplier_status: int | None = None,
    ) -> None:
        details = {"supplier_status": supplier_status} if supplier_status is not None else None
        super().__init__(ErrorCode.SUPPLIER_API_ERROR, message, details=details)
        self.supplier_status = supplier_status
