"""Identity and access management models (human administrators)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntType, IntPK, TimestampMixin, UTCDateTime, utcnow
from app.db.enums import AdminStatus


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id"),)

    id: Mapped[IntPK]
    role_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("roles.id", ondelete="CASCADE"), index=True
    )
    permission_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("permissions.id", ondelete="CASCADE"), index=True
    )


class AdminUserRole(Base):
    __tablename__ = "admin_user_roles"
    __table_args__ = (UniqueConstraint("admin_user_id", "role_id"),)

    id: Mapped[IntPK]
    admin_user_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("admin_users.id", ondelete="CASCADE"), index=True
    )
    role_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("roles.id", ondelete="RESTRICT"), index=True
    )


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[IntPK]
    code: Mapped[str] = mapped_column(String(120), unique=True)
    description: Mapped[str | None] = mapped_column(String(255))


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[IntPK]
    name: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str | None] = mapped_column(String(255))

    permissions: Mapped[list[Permission]] = relationship(
        secondary="role_permissions", lazy="selectin", order_by="Permission.code"
    )


class AdminUser(TimestampMixin, Base):
    __tablename__ = "admin_users"

    id: Mapped[IntPK]
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(150))
    status: Mapped[str] = mapped_column(String(20), default=AdminStatus.ACTIVE.value)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    failed_login_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(UTCDateTime())

    roles: Mapped[list[Role]] = relationship(
        secondary="admin_user_roles", lazy="selectin", order_by="Role.name"
    )

    @property
    def is_active(self) -> bool:
        return self.status == AdminStatus.ACTIVE.value

    def permission_codes(self) -> set[str]:
        return {p.code for role in self.roles for p in role.permissions}


class AdminSession(Base):
    """Server-side admin session. Only SHA-256 hashes of the session id and CSRF token."""

    __tablename__ = "admin_sessions"

    id: Mapped[IntPK]
    session_hash: Mapped[str] = mapped_column(String(64), unique=True)
    csrf_hash: Mapped[str] = mapped_column(String(64))
    admin_user_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("admin_users.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))

    admin_user: Mapped[AdminUser] = relationship(lazy="joined")
