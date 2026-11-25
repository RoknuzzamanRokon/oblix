"""Audit log viewer API."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.repositories.audit_repository import AuditFilter, AuditRepository
from app.schemas.audit import AuditLogOut
from app.schemas.common import Page, PageParams
from app.services.auth_service import AdminContext

router = APIRouter(tags=["admin-audit"])


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


AuditReader = Annotated[AdminContext, Depends(require_permission(Perm.AUDIT_READ))]


@router.get("/audit-logs", response_model=Page[AuditLogOut])
def list_audit_logs(
    _: AuditReader,
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    action: Annotated[str | None, Query(max_length=120)] = None,
    resource_type: Annotated[str | None, Query(max_length=80)] = None,
    resource_id: Annotated[str | None, Query(max_length=100)] = None,
    actor_admin_id: int | None = None,
    client_id: int | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
) -> Page[AuditLogOut]:
    rows, total = AuditRepository(db).search(
        AuditFilter(
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            actor_admin_id=actor_admin_id,
            client_id=client_id,
            created_from=_as_utc(created_from),
            created_to=_as_utc(created_to),
        ),
        offset=page.offset,
        limit=page.page_size,
    )
    return Page[AuditLogOut](
        items=[AuditLogOut.model_validate(r) for r in rows],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )
