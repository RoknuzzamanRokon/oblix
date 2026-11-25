"""Endpoint overrides, auth configuration and readiness of a connection profile."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.schemas.connection_config import (
    AuthConfigIn,
    AuthConfigOut,
    ConfigReport,
    EndpointOverrideIn,
    EndpointsOut,
)
from app.services.auth_service import AdminContext
from app.services.connection_config_service import ConnectionConfigService
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/profiles/{profile_id}", tags=["admin-connection-config"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.PROFILES_READ))]
Writer = Annotated[AdminContext, Depends(require_permission(Perm.PROFILES_WRITE))]


@router.get("/endpoints", response_model=EndpointsOut)
def get_endpoints(profile_id: int, _: Reader, db: DbSession) -> EndpointsOut:
    profile = ProfileService(db).get(profile_id)
    return ConnectionConfigService(db).endpoints_view(profile)


@router.put("/endpoints", response_model=EndpointsOut)
def put_endpoints(
    profile_id: int, body: list[EndpointOverrideIn], actor: Writer, db: DbSession
) -> EndpointsOut:
    profile = ProfileService(db).get(profile_id)
    service = ConnectionConfigService(db)
    service.replace_endpoints(profile, body, actor)
    return service.endpoints_view(profile)


@router.get("/auth", response_model=AuthConfigOut)
def get_auth(profile_id: int, _: Reader, db: DbSession) -> AuthConfigOut:
    profile = ProfileService(db).get(profile_id)
    return ConnectionConfigService(db).auth_view(profile)


@router.put("/auth", response_model=AuthConfigOut)
def put_auth(profile_id: int, body: AuthConfigIn, actor: Writer, db: DbSession) -> AuthConfigOut:
    profile = ProfileService(db).get(profile_id)
    service = ConnectionConfigService(db)
    service.set_auth(profile, body, actor)
    return service.auth_view(profile)


@router.get("/readiness", response_model=ConfigReport)
def readiness(profile_id: int, _: Reader, db: DbSession) -> ConfigReport:
    profile = ProfileService(db).get(profile_id)
    return ConnectionConfigService(db).report(profile)
