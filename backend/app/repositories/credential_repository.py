"""Credential rows (ciphertext only)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.credential import SupplierCredential


class CredentialRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def for_profile(self, profile_id: int) -> Sequence[SupplierCredential]:
        return self.db.scalars(
            select(SupplierCredential)
            .where(SupplierCredential.profile_id == profile_id)
            .order_by(SupplierCredential.credential_key)
        ).all()

    def for_profile_keys(
        self, profile_id: int, keys: Iterable[str]
    ) -> Sequence[SupplierCredential]:
        wanted = list(keys)
        if not wanted:
            return []
        return self.db.scalars(
            select(SupplierCredential).where(
                SupplierCredential.profile_id == profile_id,
                SupplierCredential.credential_key.in_(wanted),
            )
        ).all()

    def not_on_version(self, version: str) -> Sequence[SupplierCredential]:
        return self.db.scalars(
            select(SupplierCredential).where(SupplierCredential.encryption_key_version != version)
        ).all()
