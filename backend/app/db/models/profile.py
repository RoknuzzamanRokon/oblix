"""Client-Supplier connection profiles: the central record that owns client-specific
credentials, endpoints and auth configuration for one supplier and environment."""

from __future__ import annotations

from sqlalchemy import ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntType, IntPK, TimestampMixin
from app.db.enums import ProfileStatus
from app.db.models.client import Client
from app.db.models.supplier import Supplier


def default_key_for(client_id: int, supplier_id: int, environment: str) -> str:
    return f"{client_id}:{supplier_id}:{environment}"


class SupplierApiProfile(TimestampMixin, Base):
    __tablename__ = "supplier_api_profiles"
    __table_args__ = (
        UniqueConstraint("client_id", "profile_code"),
        # Portable "one default per (client, supplier, environment)": NULL when not default.
        UniqueConstraint("default_key"),
        Index("ix_profiles_lookup", "client_id", "supplier_id", "environment", "status"),
    )

    id: Mapped[IntPK]
    client_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("clients.id", ondelete="RESTRICT"), index=True
    )
    supplier_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("suppliers.id", ondelete="RESTRICT"), index=True
    )
    profile_code: Mapped[str] = mapped_column(String(100))
    profile_name: Mapped[str] = mapped_column(String(180))
    environment: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default=ProfileStatus.ACTIVE.value)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    default_key: Mapped[str | None] = mapped_column(String(120))
    # Profile-specific supplier base URL (validated against the supplier's allowed hosts).
    base_url: Mapped[str | None] = mapped_column(String(500))
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=90)
    retry_limit: Mapped[int] = mapped_column(Integer, default=0)
    # Guest nationality and residency this client searches with at this supplier (ISO 3166-1
    # alpha-2, e.g. "SG"). OBLIX only stores and returns it: the caller puts it in the
    # supplier's request body, OBLIX never adds it to or changes a request.
    nationality: Mapped[str | None] = mapped_column(String(2))

    client: Mapped[Client] = relationship(lazy="joined")
    supplier: Mapped[Supplier] = relationship(lazy="joined")

    @property
    def is_default(self) -> bool:
        return self.default_key is not None

    @property
    def is_active(self) -> bool:
        return self.status == ProfileStatus.ACTIVE.value
