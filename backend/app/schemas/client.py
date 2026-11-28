"""Client schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.enums import ClientStatus
from app.schemas.common import Name, UpperCode


class ClientCreate(BaseModel):
    client_code: UpperCode
    client_name: Name
    description: str | None = Field(default=None, max_length=5000)
    status: ClientStatus = ClientStatus.ACTIVE


class ClientUpdate(BaseModel):
    """client_code is immutable once created (integrations and tokens refer to it)."""

    client_name: Name | None = None
    description: str | None = Field(default=None, max_length=5000)
    status: ClientStatus | None = None


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_code: str
    client_name: str
    description: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class ClientUsage(BaseModel):
    connection_count: int = 0
    production_connection_count: int = 0
    active_token_count: int = 0
    last_used_at: datetime | None = None


class ClientListItem(ClientOut):
    """List row: the client plus usage counts (no token or credential material)."""

    usage: ClientUsage
