"""History of admin-initiated connection tests (sanitized results only)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, BigIntType, IntPK, UTCDateTime, utcnow


class ConnectionTestLog(Base):
    __tablename__ = "connection_test_logs"
    __table_args__ = (Index("ix_connection_test_logs_profile_tested", "profile_id", "tested_at"),)

    id: Mapped[IntPK]
    profile_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("supplier_api_profiles.id", ondelete="RESTRICT")
    )
    tested_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("admin_users.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(String(20))  # success | failed
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(60))
    safe_message: Mapped[str | None] = mapped_column(Text)
    tested_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
