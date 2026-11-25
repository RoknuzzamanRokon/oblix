"""Client API token schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.db.enums import ClientScope, Environment


class TokenCreate(BaseModel):
    token_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]
    environment: Environment
    scopes: list[ClientScope] = Field(min_length=1)
    expires_in_days: int | None = Field(
        default=None,
        ge=1,
        le=3650,
        description="Days until expiry. Omit for the server default; see never_expires.",
    )
    never_expires: bool = False


class TokenRotate(BaseModel):
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)


class TokenOut(BaseModel):
    id: int
    client_id: int
    client_code: str
    token_name: str
    token_prefix: str
    display_prefix: str
    environment: str
    scopes: list[str]
    status: str
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None
    rotated_from_id: int | None
    created_at: datetime


class TokenCreated(BaseModel):
    """Returned once. `raw_token` is never shown again."""

    token: TokenOut
    raw_token: str
