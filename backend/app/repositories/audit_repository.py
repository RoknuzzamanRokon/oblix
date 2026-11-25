"""Audit log queries."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.db.models.audit import AuditLog


@dataclass(frozen=True)
class AuditFilter:
    action: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    actor_admin_id: int | None = None
    client_id: int | None = None
    created_from: datetime | None = None
    created_to: datetime | None = None


class AuditRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _filtered(self, f: AuditFilter) -> Select[AuditLog]:
        stmt = select(AuditLog)
        if f.action:
            # prefix match lets callers ask for e.g. "admin.login"
            stmt = stmt.where(AuditLog.action.startswith(f.action, autoescape=True))
        if f.resource_type:
            stmt = stmt.where(AuditLog.resource_type == f.resource_type)
        if f.resource_id:
            stmt = stmt.where(AuditLog.resource_id == f.resource_id)
        if f.actor_admin_id is not None:
            stmt = stmt.where(AuditLog.actor_admin_id == f.actor_admin_id)
        if f.client_id is not None:
            stmt = stmt.where(AuditLog.client_id == f.client_id)
        if f.created_from:
            stmt = stmt.where(AuditLog.created_at >= f.created_from)
        if f.created_to:
            stmt = stmt.where(AuditLog.created_at < f.created_to)
        return stmt

    def search(self, f: AuditFilter, *, offset: int, limit: int) -> tuple[Sequence[AuditLog], int]:
        stmt = self._filtered(f)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return rows, int(total)
