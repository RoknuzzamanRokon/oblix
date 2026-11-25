"""Audit log schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_type: str
    actor_admin_id: int | None
    actor_label: str | None
    client_id: int | None
    action: str
    resource_type: str | None
    resource_id: str | None
    ip_address: str | None
    request_id: str | None
    safe_metadata: dict[str, Any] | None
    created_at: datetime
