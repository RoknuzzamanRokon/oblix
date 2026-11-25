"""Admin authentication routes."""

from __future__ import annotations

import math

from fastapi import APIRouter, Request, Response, status

from app.api.deps import AppSettings, CurrentAdmin, DbSession
from app.core.config import Settings
from app.core.errors import ErrorCode, OblixError
from app.core.rate_limit import SlidingWindowLimiter
from app.core.request_info import client_ip, user_agent
from app.db.models.iam import AdminUser
from app.schemas.auth import AdminMe, LoginRequest, LoginResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["admin-auth"])


def admin_me(admin: AdminUser) -> AdminMe:
    return AdminMe(
        id=admin.id,
        email=admin.email,
        full_name=admin.full_name,
        status=admin.status,
        roles=[r.name for r in admin.roles],
        permissions=sorted(admin.permission_codes()),
        last_login_at=admin.last_login_at,
    )


def _limiter(request: Request, settings: Settings) -> SlidingWindowLimiter:
    limiter = getattr(request.app.state, "login_limiter", None)
    if limiter is None:
        limiter = SlidingWindowLimiter(
            settings.login_ip_max_attempts, settings.login_ip_window_seconds
        )
        request.app.state.login_limiter = limiter
    return limiter


def _set_cookies(response: Response, settings: Settings, session_token: str, csrf: str) -> None:
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        settings.session_cookie_name,
        session_token,
        max_age=max_age,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
    )
    # Readable by the dashboard JS so it can echo it in the CSRF header.
    response.set_cookie(
        settings.csrf_cookie_name,
        csrf,
        max_age=max_age,
        httponly=False,
        secure=settings.secure_cookies,
        samesite="strict",
        path="/",
    )


def _clear_cookies(response: Response, settings: Settings) -> None:
    for name in (settings.session_cookie_name, settings.csrf_cookie_name):
        response.delete_cookie(name, path="/", secure=settings.secure_cookies)


@router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: DbSession,
    settings: AppSettings,
) -> LoginResponse:
    ip = client_ip(request)
    retry_after = _limiter(request, settings).hit(f"login:{ip}")
    if retry_after is not None:
        raise OblixError(
            ErrorCode.RATE_LIMITED,
            "Too many login attempts. Try again later.",
            headers={"Retry-After": str(math.ceil(retry_after))},
        )
    issued = AuthService(db, settings).login(
        body.email, body.password, ip=ip, user_agent=user_agent(request)
    )
    _set_cookies(response, settings, issued.session_token, issued.csrf_token)
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse(
        admin=admin_me(issued.admin),
        csrf_token=issued.csrf_token,
        expires_at=issued.session.expires_at,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(ctx: CurrentAdmin, response: Response, db: DbSession, settings: AppSettings) -> None:
    AuthService(db, settings).logout(ctx)
    _clear_cookies(response, settings)


@router.get("/me", response_model=AdminMe)
def me(ctx: CurrentAdmin, response: Response) -> AdminMe:
    response.headers["Cache-Control"] = "no-store"
    return admin_me(ctx.admin)
