"""Connection testing API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.schemas.common import Page, PageParams
from app.schemas.connection_test import ConnectionTestOut
from app.services.auth_service import AdminContext
from app.services.connection_test_service import ConnectionTestService
from app.services.profile_service import ProfileService

router = APIRouter(prefix="/profiles/{profile_id}", tags=["admin-connection-tests"])

Tester = Annotated[AdminContext, Depends(require_permission(Perm.CONNECTIONS_TEST))]
Reader = Annotated[AdminContext, Depends(require_permission(Perm.PROFILES_READ))]


@router.post("/test", response_model=ConnectionTestOut)
async def test_connection(profile_id: int, actor: Tester, db: DbSession) -> ConnectionTestOut:
    profile = ProfileService(db).get(profile_id)
    entry = await ConnectionTestService(db).run(profile, actor)
    return ConnectionTestOut.model_validate(entry)


@router.get("/tests", response_model=Page[ConnectionTestOut])
def test_history(
    profile_id: int, _: Reader, db: DbSession, page: Annotated[PageParams, Depends()]
) -> Page[ConnectionTestOut]:
    ProfileService(db).get(profile_id)
    rows, total = ConnectionTestService(db).history(
        profile_id, offset=page.offset, limit=page.page_size
    )
    return Page[ConnectionTestOut](
        items=[ConnectionTestOut.model_validate(r) for r in rows],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )
