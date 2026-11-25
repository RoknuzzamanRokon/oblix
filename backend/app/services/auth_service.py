"""Admin login, session validation and logout."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import delete, or_
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ErrorCode, OblixError
from app.core.security import (
    constant_time_equals,
    generate_secret,
    hash_password,
    password_needs_rehash,
    sha256_hex,
    verify_password,
)
from app.db.base import utcnow
from app.db.models.iam import AdminSession, AdminUser
from app.repositories.admin_repository import AdminRepository
from app.services import audit_service
from app.services.admin_service import normalize_email
from app.services.audit_service import AuditAction

logger = logging.getLogger("oblix.auth")

_GENERIC_LOGIN_ERROR = "Invalid email or password, or the account is temporarily locked."
_LAST_SEEN_RESOLUTION = timedelta(seconds=60)


@dataclass(frozen=True)
class IssuedSession:
    admin: AdminUser
    session: AdminSession
    session_token: str  # raw value -> cookie only, never logged or stored
    csrf_token: str


@dataclass(frozen=True)
class AdminContext:
    admin: AdminUser
    session: AdminSession
    permissions: frozenset[str]
    ip_address: str | None

    def has(self, permission: str) -> bool:
        return permission in self.permissions


class AuthService:
    def __init__(self, db: Session, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.repo = AdminRepository(db)

    # --- login ---------------------------------------------------------------------
    def login(
        self, email: str, password: str, *, ip: str | None, user_agent: str | None
    ) -> IssuedSession:
        now = utcnow()
        admin = self.repo.get_by_email(normalize_email(email))
        password_ok = verify_password(admin.password_hash if admin else None, password)

        if admin is None:
            audit_service.record(
                self.db,
                AuditAction.ADMIN_LOGIN_FAILED,
                actor_type="anonymous",
                actor_label=normalize_email(email)[:255],
                ip_address=ip,
                metadata={"reason": "unknown_email"},
            )
            self.db.commit()
            raise OblixError(ErrorCode.INVALID_CREDENTIALS, _GENERIC_LOGIN_ERROR)

        locked = admin.locked_until is not None and admin.locked_until > now
        if locked or not password_ok or not admin.is_active:
            if not locked and not password_ok:
                self._register_failure(admin, now)
            reason = _reason(locked, password_ok, admin)
            audit_service.record(
                self.db,
                AuditAction.ADMIN_LOGIN_FAILED,
                actor_type="admin",
                actor_admin_id=admin.id,
                actor_label=admin.email,
                resource_type="admin_user",
                resource_id=admin.id,
                ip_address=ip,
                metadata={"reason": reason, "locked_now": admin.locked_until is not None},
            )
            self.db.commit()
            logger.info("admin login failed", extra={"admin_id": admin.id, "reason": reason})
            raise OblixError(ErrorCode.INVALID_CREDENTIALS, _GENERIC_LOGIN_ERROR)

        admin.failed_login_count = 0
        admin.locked_until = None
        admin.last_login_at = now
        if password_needs_rehash(admin.password_hash):
            admin.password_hash = hash_password(password)

        self._purge_expired(now)
        issued = self._issue_session(admin, now, ip=ip, user_agent=user_agent)
        audit_service.record(
            self.db,
            AuditAction.ADMIN_LOGIN_SUCCEEDED,
            actor_type="admin",
            actor_admin_id=admin.id,
            actor_label=admin.email,
            resource_type="admin_user",
            resource_id=admin.id,
            ip_address=ip,
        )
        self.db.commit()
        logger.info("admin login succeeded", extra={"admin_id": admin.id})
        return issued

    def _register_failure(self, admin: AdminUser, now: datetime) -> None:
        admin.failed_login_count = (admin.failed_login_count or 0) + 1
        if admin.failed_login_count >= self.settings.login_max_failures:
            admin.locked_until = now + timedelta(minutes=self.settings.login_lockout_minutes)
            admin.failed_login_count = 0

    def _issue_session(
        self, admin: AdminUser, now: datetime, *, ip: str | None, user_agent: str | None
    ) -> IssuedSession:
        session_token = generate_secret(32)
        csrf_token = generate_secret(32)
        session = AdminSession(
            session_hash=sha256_hex(session_token),
            csrf_hash=sha256_hex(csrf_token),
            admin_user_id=admin.id,
            created_at=now,
            last_seen_at=now,
            expires_at=now + timedelta(hours=self.settings.session_ttl_hours),
            ip_address=ip,
            user_agent=user_agent,
        )
        self.repo.add_session(session)
        return IssuedSession(admin, session, session_token, csrf_token)

    def _purge_expired(self, now: datetime) -> None:
        self.db.execute(
            delete(AdminSession).where(
                or_(AdminSession.expires_at < now, AdminSession.revoked_at.is_not(None))
            )
        )

    # --- session validation --------------------------------------------------------
    def authenticate(
        self,
        session_token: str | None,
        *,
        csrf_token: str | None,
        require_csrf: bool,
        ip: str | None,
    ) -> AdminContext:
        if not session_token:
            raise OblixError(ErrorCode.NOT_AUTHENTICATED, "Authentication required.")
        session = self.repo.get_session_by_hash(sha256_hex(session_token))
        now = utcnow()
        idle_limit = timedelta(minutes=self.settings.session_idle_minutes)
        if (
            session is None
            or session.revoked_at is not None
            or session.expires_at <= now
            or now - session.last_seen_at > idle_limit
        ):
            raise OblixError(ErrorCode.NOT_AUTHENTICATED, "Session expired. Please sign in again.")

        admin = session.admin_user
        if not admin.is_active:
            session.revoked_at = now
            self.db.commit()
            raise OblixError(ErrorCode.NOT_AUTHENTICATED, "Session expired. Please sign in again.")

        if require_csrf and (
            not csrf_token or not constant_time_equals(sha256_hex(csrf_token), session.csrf_hash)
        ):
            raise OblixError(ErrorCode.CSRF_FAILED, "Missing or invalid CSRF token.")

        if now - session.last_seen_at >= _LAST_SEEN_RESOLUTION:
            session.last_seen_at = now
            self.db.commit()

        return AdminContext(
            admin=admin,
            session=session,
            permissions=frozenset(admin.permission_codes()),
            ip_address=ip,
        )

    # --- logout ------------------------------------------------------------------
    def logout(self, ctx: AdminContext) -> None:
        ctx.session.revoked_at = utcnow()
        audit_service.record(
            self.db,
            AuditAction.ADMIN_LOGOUT,
            actor=ctx,
            resource_type="admin_user",
            resource_id=ctx.admin.id,
        )
        self.db.commit()
        logger.info("admin logout", extra={"admin_id": ctx.admin.id})


def _reason(locked: bool, password_ok: bool, admin: AdminUser) -> str:
    if locked:
        return "locked"
    if not password_ok:
        return "bad_password"
    if not admin.is_active:
        return "disabled"
    return "unknown"
