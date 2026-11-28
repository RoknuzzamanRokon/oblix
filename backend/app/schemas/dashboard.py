"""Dashboard summary schema."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CountBy(BaseModel):
    total: int
    by_status: dict[str, int]


class FailedTest(BaseModel):
    profile_id: int
    profile_code: str
    client_code: str
    error_code: str | None
    tested_at: datetime


class DashboardSummary(BaseModel):
    clients: CountBy
    suppliers: CountBy
    connections: CountBy
    connections_by_environment: dict[str, int]
    active_tokens: int
    tokens_expiring_30d: int
    failed_tests_24h: list[FailedTest]


class AttentionItem(BaseModel):
    severity: str  # error | warn
    title: str
    detail: str
    resource_type: str  # profile | tokens | supplier
    resource_id: int | None = None


class HealthRow(BaseModel):
    profile_id: int
    profile_code: str
    client_code: str
    supplier_slug: str
    supplier_name: str
    environment: str
    status: str  # success | failed
    error_code: str | None
    latency_ms: int | None
    tested_at: datetime


class SystemInfo(BaseModel):
    environment: str
    version: str
    database: str
    schema_revision: str | None
    active_key_version: str | None


class DashboardDetail(DashboardSummary):
    adapters_installed: int
    attention: list[AttentionItem]
    health: list[HealthRow]
    system: SystemInfo
