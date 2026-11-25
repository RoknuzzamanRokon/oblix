"""Persistence for administrators, roles, permissions and sessions."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.iam import AdminSession, AdminUser, Permission, Role


class AdminRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # --- admin users -------------------------------------------------------------
    def get(self, admin_id: int) -> AdminUser | None:
        return self.db.get(AdminUser, admin_id)

    def get_by_email(self, email: str) -> AdminUser | None:
        return self.db.scalar(select(AdminUser).where(AdminUser.email == email.strip().lower()))

    def list(self) -> Sequence[AdminUser]:
        return self.db.scalars(select(AdminUser).order_by(AdminUser.email)).all()

    def count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(AdminUser)) or 0)

    def add(self, admin: AdminUser) -> AdminUser:
        self.db.add(admin)
        self.db.flush()
        return admin

    # --- roles / permissions -----------------------------------------------------
    def get_role(self, name: str) -> Role | None:
        return self.db.scalar(select(Role).where(Role.name == name))

    def list_roles(self) -> Sequence[Role]:
        return self.db.scalars(select(Role).order_by(Role.name)).all()

    def list_permissions(self) -> Sequence[Permission]:
        return self.db.scalars(select(Permission).order_by(Permission.code)).all()

    # --- sessions ----------------------------------------------------------------
    def get_session_by_hash(self, session_hash: str) -> AdminSession | None:
        return self.db.scalar(select(AdminSession).where(AdminSession.session_hash == session_hash))

    def add_session(self, session: AdminSession) -> AdminSession:
        self.db.add(session)
        self.db.flush()
        return session
