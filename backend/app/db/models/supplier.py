"""Supplier master data. No client-specific secrets live here."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, BigIntType, IntPK, TimestampMixin, UTCDateTime, utcnow
from app.db.enums import SupplierStatus


class Supplier(TimestampMixin, Base):
    __tablename__ = "suppliers"

    id: Mapped[IntPK]
    supplier_code: Mapped[str] = mapped_column(String(80), unique=True)
    supplier_name: Mapped[str] = mapped_column(String(180))
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default=SupplierStatus.ACTIVE.value, index=True)

    capabilities: Mapped[list[SupplierCapability]] = relationship(
        back_populates="supplier",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="SupplierCapability.capability_code",
    )
    allowed_hosts: Mapped[list[SupplierAllowedHost]] = relationship(
        back_populates="supplier",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="SupplierAllowedHost.host",
    )

    @property
    def is_active(self) -> bool:
        return self.status == SupplierStatus.ACTIVE.value

    def supports(self, operation: str) -> bool:
        return any(c.capability_code == operation and c.is_supported for c in self.capabilities)


class SupplierCapability(Base):
    __tablename__ = "supplier_capabilities"
    __table_args__ = (UniqueConstraint("supplier_id", "capability_code"),)

    id: Mapped[IntPK]
    supplier_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("suppliers.id", ondelete="CASCADE"), index=True
    )
    capability_code: Mapped[str] = mapped_column(String(80))
    is_supported: Mapped[bool] = mapped_column(Boolean, default=True)
    notes: Mapped[str | None] = mapped_column(Text)

    supplier: Mapped[Supplier] = relationship(back_populates="capabilities")


class SupplierAllowedHost(Base):
    """SSRF allowlist: supplier base URLs must point at one of these hosts."""

    __tablename__ = "supplier_allowed_hosts"
    __table_args__ = (UniqueConstraint("supplier_id", "host"),)

    id: Mapped[IntPK]
    supplier_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("suppliers.id", ondelete="CASCADE"), index=True
    )
    host: Mapped[str] = mapped_column(String(253))
    note: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    supplier: Mapped[Supplier] = relationship(back_populates="allowed_hosts")
