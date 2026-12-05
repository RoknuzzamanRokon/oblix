"""Live traffic across every client (no payloads or secrets)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.db.enums import Environment
from app.schemas.traffic import TrafficResponse
from app.services import request_log_service
from app.services.auth_service import AdminContext
from app.services.client_service import ClientService

router = APIRouter(prefix="/traffic", tags=["admin-traffic"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.CLIENTS_READ))]


@router.get("", response_model=TrafficResponse)
def traffic(
    _: Reader,
    db: DbSession,
    client_id: Annotated[int | None, Query(ge=1)] = None,
    after_id: Annotated[int | None, Query(ge=0)] = None,
    window_minutes: Annotated[int, Query(ge=5, le=1440)] = 60,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    environment: Environment | None = None,
) -> TrafficResponse:
    """Recent OBLIX API calls from all clients, or from one with ``client_id``."""
    if client_id is not None:
        ClientService(db).get(client_id)  # 404 for unknown clients
    return request_log_service.traffic(
        db,
        client_id,
        window_minutes=window_minutes,
        after_id=after_id,
        limit=limit,
        environment=environment.value if environment else None,
    )
