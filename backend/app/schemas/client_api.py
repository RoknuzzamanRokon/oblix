"""Schemas for the client-facing (machine) API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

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


class ConnectionInfo(BaseModel):
    """Safe metadata about a connection. Never includes URLs or credentials."""

    supplier: str
    supplier_name: str
    profile_code: str
    profile_name: str
    environment: str
    is_default: bool
    selected: bool
    operations: list[str]
    # Guest nationality / residency to search with (ISO 3166-1 alpha-2), null when not set.
    # The caller puts it in the supplier's request body; OBLIX does not.
    nationality: str | None


class ConnectionList(BaseModel):
    client_code: str
    environment: str
    connections: list[ConnectionInfo]


class OperationMeta(BaseModel):
    request_id: str | None
    latency_ms: int
    attempts: int
    supplier_status: int | None
    idempotent_replay: bool = False


class OperationResponse(BaseModel):
    success: bool = True
    supplier: str
    operation: str
    environment: str
    profile_code: str
    data: Any
    meta: OperationMeta
