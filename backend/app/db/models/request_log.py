"""One row per client API call: who called what, and how it went. Never payloads or secrets."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, BigIntType, IntPK, UTCDateTime, utcnow


class ClientRequestLog(Base):
    __tablename__ = "client_request_logs"
    __table_args__ = (
        Index("ix_client_request_logs_client_id_id", "client_id", "id"),
        Index("ix_client_request_logs_created_at", "created_at"),
    )

    id: Mapped[IntPK]
    client_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("clients.id", ondelete="RESTRICT")
    )
    token_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("client_api_tokens.id", ondelete="SET NULL")
    )
    profile_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("supplier_api_profiles.id", ondelete="SET NULL")
    )
    environment: Mapped[str] = mapped_column(String(20))
    method: Mapped[str] = mapped_column(String(10))
    endpoint: Mapped[str] = mapped_column(String(200))
    supplier_slug: Mapped[str | None] = mapped_column(String(100))
    operation: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20))  # success | failed
    http_status: Mapped[int] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(60))
    supplier_status: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    request_id: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
