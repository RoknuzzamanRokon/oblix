"""Schemas for the client-facing (machine) API."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ClientTokenInfo(BaseModel):
    name: str
    display_prefix: str
    environment: str
    scopes: list[str]
    expires_at: datetime | None


class ClientMe(BaseModel):
    client_code: str
    client_name: str
    environment: str
    token: ClientTokenInfo
