"""Adapter errors. Messages must be safe to return to API callers: no secrets, and no
supplier text beyond a short excerpt (`supplier_message`, at most SUPPLIER_TEXT_LIMIT
characters). The executor removes the connection's secret values from both before the
error leaves OBLIX.

Every supplier error carries `details.retryable`, so a client knows whether the same
request may work a little later (rate limit, supplier overloaded or down, timeout) or
will fail again until something changes (credentials, the request itself, account).
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ErrorCode, OblixError

SUPPLIER_TEXT_LIMIT = 300
SUPPLIER_CODE_LIMIT = 100
# Supplier statuses after which the same request may work later.
RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})
# What an adapter reports as supplier_status for a supplier's own error codes that mean
# "rate limit" / "temporarily unavailable", when the supplier itself answered HTTP 200.
RATE_LIMIT_STATUS = 429
UNAVAILABLE_STATUS = 503


def _short(value: object, limit: int) -> str | None:
    text = " ".join(str(value).split()) if value is not None else ""
    return text[:limit] or None


def supplier_details(
    *,
    retryable: bool,
    supplier_status: int | None = None,
    supplier_code: object = None,
    supplier_message: object = None,
) -> dict[str, Any]:
    details: dict[str, Any] = {}
    if supplier_status is not None:
        details["supplier_status"] = supplier_status
    code = _short(supplier_code, SUPPLIER_CODE_LIMIT)
    if code:
        details["supplier_code"] = code
    message = _short(supplier_message, SUPPLIER_TEXT_LIMIT)
    if message:
        details["supplier_message"] = message
    details["retryable"] = retryable
    return details


class SupplierAuthError(OblixError):
    def __init__(
        self,
        message: str = "The supplier rejected OBLIX authentication.",
        *,
        supplier_status: int | None = None,
        supplier_code: object = None,
        supplier_message: object = None,
    ) -> None:
        super().__init__(
            ErrorCode.SUPPLIER_AUTH_FAILED,
            message,
            details=supplier_details(
                retryable=False,
                supplier_status=supplier_status,
                supplier_code=supplier_code,
                supplier_message=supplier_message,
            ),
        )
        self.supplier_status = supplier_status
        self.retryable = False


class SupplierTimeoutError(OblixError):
    def __init__(self, message: str = "The supplier did not respond in time.") -> None:
        super().__init__(
            ErrorCode.SUPPLIER_TIMEOUT, message, details=supplier_details(retryable=True)
        )
        self.supplier_status = None
        self.retryable = True


class SupplierApiError(OblixError):
    def __init__(
        self,
        message: str = "The supplier returned an error.",
        *,
        supplier_status: int | None = None,
        supplier_code: object = None,
        supplier_message: object = None,
        retryable: bool | None = None,
    ) -> None:
        if retryable is None:
            retryable = supplier_status in RETRYABLE_STATUSES
        super().__init__(
            ErrorCode.SUPPLIER_API_ERROR,
            message,
            details=supplier_details(
                retryable=retryable,
                supplier_status=supplier_status,
                supplier_code=supplier_code,
                supplier_message=supplier_message,
            ),
        )
        self.supplier_status = supplier_status
        self.retryable = retryable
