"""Per-profile endpoint overrides and authentication configuration (non-secret only)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, BigIntType, IntPK, TimestampMixin


class SupplierEndpointConfig(TimestampMixin, Base):
    """Overrides the adapter's default endpoint for one operation of one profile."""

    __tablename__ = "supplier_endpoint_configs"
    __table_args__ = (UniqueConstraint("profile_id", "endpoint_key"),)

    id: Mapped[IntPK]
    profile_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("supplier_api_profiles.id", ondelete="CASCADE"), index=True
    )
    endpoint_key: Mapped[str] = mapped_column(String(100))
    base_url: Mapped[str | None] = mapped_column(String(500))  # None -> profile base_url
    path: Mapped[str | None] = mapped_column(String(500))  # None -> adapter default path
    http_method: Mapped[str | None] = mapped_column(String(10))
    content_type: Mapped[str | None] = mapped_column(String(100))
    extra_config: Mapped[dict[str, Any] | None] = mapped_column(JSON)


class SupplierAuthConfig(TimestampMixin, Base):
    """How a profile authenticates to the supplier. Secrets live in supplier_credentials."""

    __tablename__ = "supplier_auth_configs"

    id: Mapped[IntPK]
    profile_id: Mapped[int] = mapped_column(
        BigIntType,
        ForeignKey("supplier_api_profiles.id", ondelete="CASCADE"),
        unique=True,
    )
    auth_type: Mapped[str] = mapped_column(String(40))
    auth_config: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    token_endpoint: Mapped[str | None] = mapped_column(String(500))
