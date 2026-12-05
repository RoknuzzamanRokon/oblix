"""Live traffic view of client API calls, for one client or all of them (no payloads or secrets)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class TrafficEvent(BaseModel):
    id: int
    client_id: int
    created_at: datetime
    method: str
    endpoint: str
    environment: str
    supplier_slug: str | None
    operation: str
    profile_id: int | None
    token_id: int | None
    status: str
    http_status: int
    error_code: str | None
    supplier_status: int | None
    latency_ms: int
    attempts: int
    request_id: str | None
    token_name: str | None = None
    token_prefix: str | None = None
    blocked_at_oblix: bool = False


class TrafficApp(BaseModel):
    """One consuming application, i.e. one client token."""

    client_id: int
    token_id: int | None
    token_name: str
    token_prefix: str | None
    environment: str
    count: int
    failed: int
    last_at: datetime


class TrafficClient(BaseModel):
    """One client's calls in the window."""

    client_id: int
    client_code: str
    client_name: str
    count: int
    failed: int
    last_minute: int
    p95_ms: int | None
    last_at: datetime
    per_minute: list[int]


class TrafficProblem(BaseModel):
    client_id: int
    error_code: str
    operation: str
    supplier_slug: str | None
    blocked_at_oblix: bool
    count: int
    last_at: datetime


class TrafficEndpoint(BaseModel):
    """One OBLIX route (method + path), across environments."""

    method: str
    endpoint: str
    supplier_slug: str | None
    operation: str
    count: int
    failed: int
    last_minute: int
    avg_ms: int
    p50_ms: int | None
    p95_ms: int | None
    last_status: str
    last_http_status: int
    last_error_code: str | None
    last_at: datetime


class TrafficSupplier(BaseModel):
    """Calls on a supplier's routes, any operation."""

    supplier_slug: str
    count: int
    failed: int
    last_minute: int
    p95_ms: int | None


class TrafficCell(BaseModel):
    """One client's calls to one supplier."""

    client_id: int
    supplier_slug: str
    count: int
    failed: int
    p95_ms: int | None


class TrafficSummary(BaseModel):
    total: int
    failed: int
    blocked: int
    success_rate: float | None
    p50_ms: int | None
    p95_ms: int | None
    per_minute: list[int]
    failed_per_minute: list[int]
    truncated: bool


class TrafficResponse(BaseModel):
    client_id: int | None
    environment: str | None
    window_minutes: int
    generated_at: datetime
    latest_id: int | None
    events: list[TrafficEvent]
    summary: TrafficSummary
    clients: list[TrafficClient]
    endpoints: list[TrafficEndpoint]
    suppliers: list[TrafficSupplier]
    cells: list[TrafficCell]
    apps: list[TrafficApp]
    problems: list[TrafficProblem]
