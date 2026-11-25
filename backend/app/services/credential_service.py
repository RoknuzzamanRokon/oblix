"""Credential vault: encrypt-on-write, masked listing, controlled decryption.

Decryption happens only in `load_secrets()` (used by the connection resolver) and in the
re-encryption maintenance job. Plaintext is never logged, stored or returned by APIs.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator, Mapping

from sqlalchemy.orm import Session

from app.core.encryption import (
    DecryptionError,
    EncryptionConfigError,
    credential_aad,
    decrypt,
    encrypt,
    get_keyring,
    key_version_of,
)
from app.core.errors import ErrorCode, OblixError
from app.db.base import utcnow
from app.db.models.credential import SupplierCredential
from app.db.models.profile import SupplierApiProfile
from app.repositories.credential_repository import CredentialRepository
from app.schemas.credential import CredentialStatus, CredentialsUpdate
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext

logger = logging.getLogger("oblix.vault")

MASK = "••••••••"


class SecretBag(Mapping[str, str]):
    """Decrypted credentials for one supplier call. repr/str never show values."""

    __slots__ = ("_values",)

    def __init__(self, values: dict[str, str]) -> None:
        self._values = dict(values)

    def __getitem__(self, key: str) -> str:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __repr__(self) -> str:
        return f"SecretBag(keys={sorted(self._values)})"

    __str__ = __repr__


def _config_error(message: str) -> OblixError:
    return OblixError(ErrorCode.CREDENTIAL_CONFIGURATION_ERROR, message)


class CredentialService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = CredentialRepository(db)

    # --- admin: listing ------------------------------------------------------------
    def list_status(self, profile_id: int) -> list[CredentialStatus]:
        return [
            CredentialStatus(
                credential_key=c.credential_key,
                credential_type=c.credential_type,
                is_set=bool(c.encrypted_value),
                masked_value=MASK,
                encryption_key_version=c.encryption_key_version,
                expires_at=c.expires_at,
                last_rotated_at=c.last_rotated_at,
                updated_at=c.updated_at,
            )
            for c in self.repo.for_profile(profile_id)
        ]

    # --- admin: write --------------------------------------------------------------
    def update(
        self, profile: SupplierApiProfile, data: CredentialsUpdate, actor: AdminContext
    ) -> None:
        keys = [c.credential_key for c in data.credentials]
        if len(set(keys)) != len(keys):
            raise OblixError(ErrorCode.VALIDATION_ERROR, "Duplicate credential keys in request.")
        overlap = set(keys) & set(data.remove)
        if overlap:
            raise OblixError(
                ErrorCode.VALIDATION_ERROR, "A key cannot be both set and removed in one request."
            )
        try:
            ring = get_keyring()
        except EncryptionConfigError as exc:
            raise _config_error("Credential encryption is not configured on the server.") from exc

        existing = {c.credential_key: c for c in self.repo.for_profile(profile.id)}
        now = utcnow()
        changed: list[str] = []
        for item in data.credentials:
            value = item.value.get_secret_value()
            if not value:
                raise OblixError(ErrorCode.VALIDATION_ERROR, "Credential values cannot be empty.")
            if len(value) > 16_384:
                raise OblixError(ErrorCode.VALIDATION_ERROR, "Credential value is too long.")
            blob = encrypt(value, credential_aad(profile.id, item.credential_key), ring)
            row = existing.get(item.credential_key)
            if row is None:
                row = SupplierCredential(profile_id=profile.id, credential_key=item.credential_key)
                self.db.add(row)
            else:
                row.last_rotated_at = now
            row.encrypted_value = blob
            row.encryption_key_version = ring.active_version
            row.credential_type = item.credential_type.value
            row.expires_at = item.expires_at
            changed.append(item.credential_key)

        removed = [k for k in data.remove if k in existing]
        for key in removed:
            self.db.delete(existing[key])

        if changed:
            audit_service.record(
                self.db,
                AuditAction.CREDENTIALS_UPDATED,
                actor=actor,
                client_id=profile.client_id,
                resource_type="profile",
                resource_id=profile.id,
                metadata={"keys": sorted(changed)},
            )
        if removed:
            audit_service.record(
                self.db,
                AuditAction.CREDENTIALS_DELETED,
                actor=actor,
                client_id=profile.client_id,
                resource_type="profile",
                resource_id=profile.id,
                metadata={"keys": sorted(removed)},
            )
        self.db.commit()

    # --- runtime: decryption -------------------------------------------------------
    def load_secrets(self, profile: SupplierApiProfile, required: Iterable[str]) -> SecretBag:
        """Decrypt exactly the required keys of this profile (in memory only)."""
        wanted = sorted(set(required))
        rows = {c.credential_key: c for c in self.repo.for_profile_keys(profile.id, wanted)}
        missing = [k for k in wanted if k not in rows]
        if missing:
            raise _config_error(
                f"Supplier connection is missing required credentials: {', '.join(missing)}."
            )
        now = utcnow()
        expired = [k for k, c in rows.items() if c.expires_at is not None and c.expires_at <= now]
        if expired:
            raise _config_error(f"Supplier credentials have expired: {', '.join(sorted(expired))}.")
        try:
            ring = get_keyring()
            values = {
                key: decrypt(row.encrypted_value, credential_aad(profile.id, key), ring)
                for key, row in rows.items()
            }
        except (DecryptionError, EncryptionConfigError) as exc:
            logger.error(
                "credential decryption failed",
                extra={"profile_id": profile.id, "error": type(exc).__name__},
            )
            raise _config_error("Stored supplier credentials could not be decrypted.") from exc
        return SecretBag(values)

    # --- maintenance: key rotation -------------------------------------------------
    def reencrypt_all(self, *, dry_run: bool = False) -> int:
        ring = get_keyring()
        rows = self.repo.not_on_version(ring.active_version)
        for row in rows:
            aad = credential_aad(row.profile_id, row.credential_key)
            plaintext = decrypt(row.encrypted_value, aad, ring)
            if not dry_run:
                row.encrypted_value = encrypt(plaintext, aad, ring)
                row.encryption_key_version = key_version_of(row.encrypted_value)
        if not dry_run and rows:
            audit_service.record(
                self.db,
                AuditAction.CREDENTIALS_REENCRYPTED,
                actor_type="system",
                metadata={"rows": len(rows), "to_version": ring.active_version},
            )
            self.db.commit()
        return len(rows)
