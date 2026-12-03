"""Connection profile schemas."""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.db.enums import Environment, ProfileStatus
from app.schemas.common import Name, UpperCode

_COUNTRY = re.compile(r"[A-Za-z]{2}")

NATIONALITY_DESCRIPTION = (
    "Guest nationality and residency for this connection: ISO 3166-1 alpha-2 country code "
    "(e.g. SG), stored upper case. OBLIX only stores and returns it; it is never added to "
    "a supplier request."
)


def country_code(value: str | None, *, empty_clears: bool) -> str | None:
    """'sg' -> 'SG'. Anything but two letters is refused; an empty string clears it only
    where `empty_clears` (updates)."""
    if value is None:
        return None
    code = value.strip()
    if not code and empty_clears:
        return None
    if not _COUNTRY.fullmatch(code):
        raise ValueError("must be a 2-letter ISO 3166-1 country code, e.g. SG")
    return code.upper()


class ProfileCreate(BaseModel):
    client_id: int
    supplier_id: int
    profile_code: UpperCode
    profile_name: Name
    environment: Environment
    status: ProfileStatus = ProfileStatus.ACTIVE
    priority: int = Field(default=100, ge=0, le=10_000)
    is_default: bool | None = Field(
        default=None,
        description="Default profile for client/supplier/environment. "
        "Omitted: becomes default if it is the first one.",
    )
    base_url: str | None = Field(default=None, max_length=500)
    timeout_seconds: int = Field(default=90, ge=1, le=300)
    retry_limit: int = Field(default=0, ge=0, le=5)
    nationality: str | None = Field(default=None, description=NATIONALITY_DESCRIPTION)
    auth_config: dict[str, str | int | bool] | None = Field(
        default=None,
        description="Non-secret authentication settings, saved with the adapter's default "
        "auth type (e.g. TravelgateX's access and client). Required when the supplier's "
        "adapter has required settings; otherwise optional.",
    )

    @field_validator("nationality")
    @classmethod
    def _nationality(cls, value: str | None) -> str | None:
        return country_code(value, empty_clears=False)


class ProfileUpdate(BaseModel):
    """client, supplier, environment and profile_code are immutable."""

    profile_name: Name | None = None
    status: ProfileStatus | None = None
    priority: int | None = Field(default=None, ge=0, le=10_000)
    base_url: str | None = Field(
        default=None, max_length=500, description="Empty string clears it."
    )
    timeout_seconds: int | None = Field(default=None, ge=1, le=300)
    retry_limit: int | None = Field(default=None, ge=0, le=5)
    nationality: str | None = Field(
        default=None, description=f"{NATIONALITY_DESCRIPTION} Empty string or null clears it."
    )

    @field_validator("nationality")
    @classmethod
    def _nationality(cls, value: str | None) -> str | None:
        return country_code(value, empty_clears=True)


class ProfileOut(BaseModel):
    id: int
    client_id: int
    client_code: str
    client_name: str
    supplier_id: int
    supplier_code: str
    supplier_name: str
    supplier_slug: str
    profile_code: str
    profile_name: str
    environment: str
    status: str
    priority: int
    is_default: bool
    base_url: str | None
    timeout_seconds: int
    retry_limit: int
    nationality: str | None
    created_at: datetime
    updated_at: datetime


class ReadinessSummary(BaseModel):
    ready: bool
    label: str
    issues: int


class LastTest(BaseModel):
    status: str
    error_code: str | None
    latency_ms: int | None
    tested_at: datetime


class ProfileListItem(ProfileOut):
    readiness: ReadinessSummary
    last_test: LastTest | None
