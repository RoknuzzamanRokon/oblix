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
