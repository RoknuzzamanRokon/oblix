"""Shared FastAPI dependencies."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import ErrorCode, OblixError
from app.core.permissions import Perm
from app.core.request_info import client_ip
from app.db.enums import ClientScope
from app.db.session import get_db
from app.services.auth_service import AdminContext, AuthService
from app.services.client_auth_service import (
    ClientContext,
    authenticate_client,
    require_scope_in,
)

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def get_admin_context(request: Request, db: DbSession, settings: AppSettings) -> AdminContext:
    """Authenticates the admin session cookie and enforces CSRF on unsafe methods."""
    return AuthService(db, settings).authenticate(
        request.cookies.get(settings.session_cookie_name),
        csrf_token=request.headers.get(settings.csrf_header_name),
        require_csrf=request.method not in _SAFE_METHODS,
        ip=client_ip(request),
    )


CurrentAdmin = Annotated[AdminContext, Depends(get_admin_context)]


def require_permission(*perms: Perm) -> Callable[[AdminContext], AdminContext]:
    """Dependency factory: the admin must hold every listed permission."""

    def dependency(ctx: CurrentAdmin) -> AdminContext:
        missing = [p.value for p in perms if not ctx.has(p.value)]
        if missing:
            raise OblixError(
                ErrorCode.PERMISSION_DENIED,
                "You do not have permission to perform this action.",
                details={"missing": missing},
            )
        return ctx

    return dependency


# --- Client (machine) authentication ---------------------------------------------


def get_client_context(request: Request, db: DbSession) -> ClientContext:
    """Authenticates `Authorization: Bearer oblix_...`. Body/query identity is never used."""
    return authenticate_client(db, request.headers.get("authorization"))


CurrentClient = Annotated[ClientContext, Depends(get_client_context)]


def require_scope(scope: ClientScope) -> Callable[[ClientContext], ClientContext]:
    def dependency(ctx: CurrentClient) -> ClientContext:
        require_scope_in(ctx, scope.value)
        return ctx

    return dependency
