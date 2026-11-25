"""Clients: tenants that use OBLIX (a business, customer or application group)."""

from __future__ import annotations

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, IntPK, TimestampMixin
from app.db.enums import ClientStatus


class Client(TimestampMixin, Base):
    __tablename__ = "clients"

    id: Mapped[IntPK]
    client_code: Mapped[str] = mapped_column(String(80), unique=True)
    client_name: Mapped[str] = mapped_column(String(180))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default=ClientStatus.ACTIVE.value, index=True)

    @property
    def is_active(self) -> bool:
        return self.status == ClientStatus.ACTIVE.value
