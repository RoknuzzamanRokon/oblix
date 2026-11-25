"""Administrators and roles (read-only for now)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.repositories.admin_repository import AdminRepository
from app.schemas.auth import AdminSummary, RoleOut
from app.services.auth_service import AdminContext

router = APIRouter(tags=["admin-admins"])

AdminsReader = Annotated[AdminContext, Depends(require_permission(Perm.ADMINS_READ))]


@router.get("/admins", response_model=list[AdminSummary])
def list_admins(_: AdminsReader, db: DbSession) -> list[AdminSummary]:
    return [
        AdminSummary(
            id=a.id,
            email=a.email,
            full_name=a.full_name,
            status=a.status,
            roles=[r.name for r in a.roles],
            last_login_at=a.last_login_at,
            created_at=a.created_at,
        )
        for a in AdminRepository(db).list()
    ]


@router.get("/roles", response_model=list[RoleOut])
def list_roles(_: AdminsReader, db: DbSession) -> list[RoleOut]:
    return [
        RoleOut(name=r.name, description=r.description, permissions=[p.code for p in r.permissions])
        for r in AdminRepository(db).list_roles()
    ]
