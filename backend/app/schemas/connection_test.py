"""Connection test schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ConnectionTestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profile_id: int
    tested_by: int | None
    status: str
    latency_ms: int | None
    error_code: str | None
    safe_message: str | None
    tested_at: datetime
