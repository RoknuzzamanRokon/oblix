"""Encrypted supplier credential values, one row per (profile, credential_key)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, BigIntType, IntPK, TimestampMixin, UTCDateTime


class SupplierCredential(TimestampMixin, Base):
    __tablename__ = "supplier_credentials"
    __table_args__ = (UniqueConstraint("profile_id", "credential_key"),)

    id: Mapped[IntPK]
    profile_id: Mapped[int] = mapped_column(
        BigIntType, ForeignKey("supplier_api_profiles.id", ondelete="CASCADE"), index=True
    )
    credential_key: Mapped[str] = mapped_column(String(120))
    # AES-256-GCM blob (see app.core.encryption). Never plaintext.
    encrypted_value: Mapped[str] = mapped_column(Text)
    encryption_key_version: Mapped[str] = mapped_column(String(40))
    credential_type: Mapped[str] = mapped_column(String(30))
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    last_rotated_at: Mapped[datetime | None] = mapped_column(UTCDateTime())

    def __repr__(self) -> str:
        return (
            f"SupplierCredential(id={self.id}, profile_id={self.profile_id}, "
            f"key={self.credential_key!r}, value=***)"
        )
