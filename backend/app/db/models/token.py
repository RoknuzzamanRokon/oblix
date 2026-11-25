"""Client API tokens used by consuming applications to call OBLIX."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntType, IntPK, UTCDateTime, utcnow
from app.db.models.client import Client


class ClientApiToken(Base):
    __tablename__ = "client_api_tokens"

    id: Mapped[IntPK]
    client_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("clients.id", ondelete="RESTRICT"), index=True
    )
    token_name: Mapped[str] = mapped_column(String(120))
    token_prefix: Mapped[str] = mapped_column(String(16), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    environment: Mapped[str] = mapped_column(String(20))
    scopes: Mapped[list[str]] = mapped_column(JSON, default=list)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_used_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    revoked_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("admin_users.id", ondelete="RESTRICT")
    )
    rotated_from_id: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("client_api_tokens.id", ondelete="SET NULL")
    )
    created_by: Mapped[int | None] = mapped_column(
        BigIntType, ForeignKey("admin_users.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    client: Mapped[Client] = relationship(lazy="joined")

    def status_at(self, now: datetime) -> str:
        if self.revoked_at is not None:
            return "revoked"
        if self.expires_at is not None and self.expires_at <= now:
            return "expired"
        return "active"

    @property
    def display_prefix(self) -> str:
        return f"oblix_{self.environment}_{self.token_prefix}"
