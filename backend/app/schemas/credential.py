"""Credential vault schemas. Values are write-only: they are never returned."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, SecretStr, StringConstraints

from app.db.enums import CredentialType

_KEY_PATTERN = r"^[A-Za-z][A-Za-z0-9_]{0,119}$"  # stored lower-case

CredentialKey = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, pattern=_KEY_PATTERN)
]


class CredentialIn(BaseModel):
    credential_key: CredentialKey
    value: SecretStr = Field(description="Write-only. Never returned by any API.")
    credential_type: CredentialType = CredentialType.SECRET
    expires_at: datetime | None = None


class CredentialsUpdate(BaseModel):
    """Upsert the given keys; keys not mentioned are left unchanged."""

    credentials: list[CredentialIn] = Field(default_factory=list, max_length=50)
    remove: list[CredentialKey] = Field(default_factory=list, max_length=50)


class CredentialStatus(BaseModel):
    credential_key: str
    credential_type: str
    is_set: bool
    masked_value: str
    encryption_key_version: str
    expires_at: datetime | None
    last_rotated_at: datetime | None
    updated_at: datetime


class CredentialList(BaseModel):
    profile_id: int
    credentials: list[CredentialStatus]
    required_keys: list[str] = Field(default_factory=list)
    missing_keys: list[str] = Field(default_factory=list)
