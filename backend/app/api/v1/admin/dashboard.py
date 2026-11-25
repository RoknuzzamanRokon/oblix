"""Dashboard summary API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.schemas.dashboard import DashboardSummary
from app.services import dashboard_service
from app.services.auth_service import AdminContext

router = APIRouter(tags=["admin-dashboard"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.DASHBOARD_READ))]


@router.get("/dashboard", response_model=DashboardSummary)
def dashboard(_: Reader, db: DbSession) -> DashboardSummary:
    return dashboard_service.summary(db)
