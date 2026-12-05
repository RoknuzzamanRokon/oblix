"""Error codes, the OBLIX exception type and the standard error envelope.

Error envelope:
    {"success": false, "error": {"code": "...", "message": "...", "details": ...},
     "request_id": "..."}
"""

from __future__ import annotations

import logging
from enum import StrEnum
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.context import get_request_id
from app.core.redaction import redact

logger = logging.getLogger("oblix.errors")


class ErrorCode(StrEnum):
    # Generic
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    RATE_LIMITED = "RATE_LIMITED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    # Admin auth
    NOT_AUTHENTICATED = "NOT_AUTHENTICATED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    CSRF_FAILED = "CSRF_FAILED"
    # Client auth
    INVALID_CLIENT_TOKEN = "INVALID_CLIENT_TOKEN"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"
    TOKEN_REVOKED = "TOKEN_REVOKED"
    CLIENT_DISABLED = "CLIENT_DISABLED"
    INSUFFICIENT_SCOPE = "INSUFFICIENT_SCOPE"
    # Supplier / connection
    SUPPLIER_NOT_FOUND = "SUPPLIER_NOT_FOUND"
    SUPPLIER_DISABLED = "SUPPLIER_DISABLED"
    SUPPLIER_ACCESS_DENIED = "SUPPLIER_ACCESS_DENIED"
    SUPPLIER_CONNECTION_NOT_CONFIGURED = "SUPPLIER_CONNECTION_NOT_CONFIGURED"
    SUPPLIER_CONNECTION_DISABLED = "SUPPLIER_CONNECTION_DISABLED"
    OPERATION_NOT_SUPPORTED = "OPERATION_NOT_SUPPORTED"
    CREDENTIAL_CONFIGURATION_ERROR = "CREDENTIAL_CONFIGURATION_ERROR"
    ENDPOINT_CONFIGURATION_ERROR = "ENDPOINT_CONFIGURATION_ERROR"
    SUPPLIER_AUTH_FAILED = "SUPPLIER_AUTH_FAILED"
    SUPPLIER_TIMEOUT = "SUPPLIER_TIMEOUT"
    SUPPLIER_API_ERROR = "SUPPLIER_API_ERROR"
    SUPPLIER_RESPONSE_TOO_LARGE = "SUPPLIER_RESPONSE_TOO_LARGE"


DEFAULT_STATUS: dict[ErrorCode, int] = {
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.METHOD_NOT_ALLOWED: 405,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.NOT_AUTHENTICATED: 401,
    ErrorCode.INVALID_CREDENTIALS: 401,
    ErrorCode.PERMISSION_DENIED: 403,
    ErrorCode.CSRF_FAILED: 403,
    ErrorCode.INVALID_CLIENT_TOKEN: 401,
    ErrorCode.TOKEN_EXPIRED: 401,
    ErrorCode.TOKEN_REVOKED: 401,
    ErrorCode.CLIENT_DISABLED: 403,
    ErrorCode.INSUFFICIENT_SCOPE: 403,
    ErrorCode.SUPPLIER_NOT_FOUND: 404,
    ErrorCode.SUPPLIER_DISABLED: 403,
    ErrorCode.SUPPLIER_ACCESS_DENIED: 403,
    ErrorCode.SUPPLIER_CONNECTION_NOT_CONFIGURED: 404,
    ErrorCode.SUPPLIER_CONNECTION_DISABLED: 403,
    ErrorCode.OPERATION_NOT_SUPPORTED: 400,
    ErrorCode.CREDENTIAL_CONFIGURATION_ERROR: 500,
    ErrorCode.ENDPOINT_CONFIGURATION_ERROR: 500,
    ErrorCode.SUPPLIER_AUTH_FAILED: 502,
    ErrorCode.SUPPLIER_TIMEOUT: 504,
    ErrorCode.SUPPLIER_API_ERROR: 502,
    ErrorCode.SUPPLIER_RESPONSE_TOO_LARGE: 502,
}


class OblixError(Exception):
    """Base application error. `message` must be safe to show to API callers."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        status_code: int | None = None,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code or DEFAULT_STATUS.get(code, 400)
        self.details = details
        self.headers = headers


def error_body(
    code: str, message: str, details: Any = None, request_id: str | None = None
) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"success": False, "error": error, "request_id": request_id or get_request_id()}


def _response(
    status: int,
    code: str,
    message: str,
    details: Any = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status, content=error_body(code, message, details), headers=headers
    )


async def _oblix_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, OblixError)
    return _response(
        exc.status_code, exc.code, exc.message, redact(exc.details), headers=exc.headers
    )


async def _validation_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    # Never echo the submitted input back: it may contain secrets.
    details = [
        {
            "loc": [str(p) for p in err.get("loc", ())],
            "msg": err.get("msg"),
            "type": err.get("type"),
        }
        for err in exc.errors()
    ]
    return _response(422, ErrorCode.VALIDATION_ERROR, "Request validation failed.", details)


_HTTP_CODE_MAP = {
    401: ErrorCode.NOT_AUTHENTICATED,
    403: ErrorCode.PERMISSION_DENIED,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
    409: ErrorCode.CONFLICT,
    429: ErrorCode.RATE_LIMITED,
}


async def _http_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = _HTTP_CODE_MAP.get(exc.status_code, ErrorCode.INTERNAL_ERROR)
    message = exc.detail if isinstance(exc.detail, str) else "Request failed."
    headers = getattr(exc, "headers", None)
    return _response(exc.status_code, code, message, headers=headers)


async def _unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    logger.error(
        "Unhandled exception: %s",
        type(exc).__name__,
        exc_info=exc,
        extra={"request_id": request_id},
    )
    return JSONResponse(
        status_code=500,
        content=error_body(
            ErrorCode.INTERNAL_ERROR, "An internal error occurred.", request_id=request_id
        ),
        headers={"x-request-id": request_id} if request_id else None,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(OblixError, _oblix_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(Exception, _unhandled_error_handler)
