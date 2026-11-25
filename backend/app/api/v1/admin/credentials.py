"""Credential vault API (write-only values, masked listing)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.schemas.credential import CredentialList, CredentialsUpdate
from app.services.auth_service import AdminContext
from app.services.connection_config_service import ConnectionConfigService
from app.services.credential_service import CredentialService
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/profiles/{profile_id}/credentials", tags=["admin-credentials"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.CREDENTIALS_READ))]
Writer = Annotated[AdminContext, Depends(require_permission(Perm.CREDENTIALS_WRITE))]


def _listing(db: DbSession, profile_id: int) -> CredentialList:
    profile = ProfileService(db).get(profile_id)
    report = ConnectionConfigService(db).report(profile)
    return CredentialList(
        profile_id=profile_id,
        credentials=CredentialService(db).list_status(profile_id),
        required_keys=report.required_credentials,
        missing_keys=report.missing_credentials,
    )


@router.get("", response_model=CredentialList)
def list_credentials(
    profile_id: int, _: Reader, db: DbSession, response: Response
) -> CredentialList:
    ProfileService(db).get(profile_id)
    response.headers["Cache-Control"] = "no-store"
    return _listing(db, profile_id)


@router.put("", response_model=CredentialList)
def update_credentials(
    profile_id: int, body: CredentialsUpdate, actor: Writer, db: DbSession, response: Response
) -> CredentialList:
    profile = ProfileService(db).get(profile_id)
    CredentialService(db).update(profile, body, actor)
    response.headers["Cache-Control"] = "no-store"
    return _listing(db, profile_id)
