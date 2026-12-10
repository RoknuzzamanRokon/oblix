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
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext, AuthService
from app.services.client_auth_service import (
    ClientContext,
    authenticate_as_token,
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


ACT_AS_TOKEN_HEADER = "X-Oblix-Act-As-Token"


def get_client_context(request: Request, db: DbSession, settings: AppSettings) -> ClientContext:
    """Authenticates `Authorization: Bearer oblix_...`. Body/query identity is never used.

    The admin Playground sends instead the admin session (cookie, plus CSRF on POST) and
    `X-Oblix-Act-As-Token: <token id>`: OBLIX keeps only token hashes, so this is how an
    administrator calls as an existing token. It needs tokens.write, which can already issue a
    token for any client, and every such call is in the audit log.
    """
    act_as = request.headers.get(ACT_AS_TOKEN_HEADER)
    if act_as is None:
        return authenticate_client(db, request.headers.get("authorization"))
    if request.headers.get("authorization"):
        raise OblixError(
            ErrorCode.VALIDATION_ERROR,
            f"Send either a bearer token or {ACT_AS_TOKEN_HEADER}, not both.",
        )
    admin = get_admin_context(request, db, settings)
    if not admin.has(Perm.TOKENS_WRITE.value):
        raise OblixError(
            ErrorCode.PERMISSION_DENIED,
            "You do not have permission to perform this action.",
            details={"missing": [Perm.TOKENS_WRITE.value]},
        )
    ctx = authenticate_as_token(db, act_as)
    audit_service.record(
        db,
        AuditAction.TOKEN_USED_BY_ADMIN,
        actor=admin,
        client_id=ctx.client_id,
        resource_type="client_api_token",
        resource_id=ctx.token.id,
        metadata={"method": request.method, "path": request.url.path},
    )
    db.commit()
    return ctx


CurrentClient = Annotated[ClientContext, Depends(get_client_context)]


def require_scope(scope: ClientScope) -> Callable[[ClientContext], ClientContext]:
    def dependency(ctx: CurrentClient) -> ClientContext:
        require_scope_in(ctx, scope.value)
        return ctx

    return dependency
