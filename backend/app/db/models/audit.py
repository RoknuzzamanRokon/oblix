"""Audit trail of security-relevant actions. Rows are never updated or deleted."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, BigIntType, IntPK, UTCDateTime, utcnow


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_resource", "resource_type", "resource_id"),
        Index("ix_audit_logs_created_at", "created_at"),
    )

    id: Mapped[IntPK]
    actor_type: Mapped[str] = mapped_column(String(20))  # admin | client | system | anonymous
    actor_admin_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("admin_users.id", ondelete="RESTRICT"), index=True
    )
    actor_label: Mapped[str | None] = mapped_column(String(255))
    client_id: Mapped[int | None] = mapped_column(BigIntType, index=True)
    action: Mapped[str] = mapped_column(String(120), index=True)
    resource_type: Mapped[str | None] = mapped_column(String(80))
    resource_id: Mapped[str | None] = mapped_column(String(100))
    ip_address: Mapped[str | None] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(64))
    safe_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
