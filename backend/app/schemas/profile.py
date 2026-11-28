"""Connection profile schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.db.enums import Environment, ProfileStatus
from app.schemas.common import Name, UpperCode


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
    timeout_seconds: int = Field(default=30, ge=1, le=300)
    retry_limit: int = Field(default=1, ge=0, le=5)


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
