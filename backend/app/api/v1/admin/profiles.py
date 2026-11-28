"""Connection profile API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.db.enums import Environment, ProfileStatus
from app.repositories.profile_repository import ProfileFilter, ProfileRepository
from app.schemas.common import Page, PageParams
from app.schemas.profile import ProfileCreate, ProfileListItem, ProfileOut, ProfileUpdate
from app.services.auth_service import AdminContext
from app.services.profile_service import ProfileService, profile_list_items, profile_out

router = APIRouter(prefix="/profiles", tags=["admin-profiles"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.PROFILES_READ))]
Writer = Annotated[AdminContext, Depends(require_permission(Perm.PROFILES_WRITE))]


@router.get("", response_model=Page[ProfileListItem])
def list_profiles(
    _: Reader,
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    client_id: int | None = None,
    supplier_id: int | None = None,
    environment: Environment | None = None,
    status_: Annotated[ProfileStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> Page[ProfileListItem]:
    rows, total = ProfileRepository(db).search(
        ProfileFilter(
            client_id=client_id,
            supplier_id=supplier_id,
            environment=environment.value if environment else None,
            status=status_.value if status_ else None,
            search=search,
        ),
        offset=page.offset,
        limit=page.page_size,
    )
    return Page[ProfileListItem](
        items=profile_list_items(db, rows),
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.post("", response_model=ProfileOut, status_code=status.HTTP_201_CREATED)
def create_profile(body: ProfileCreate, actor: Writer, db: DbSession) -> ProfileOut:
    return profile_out(ProfileService(db).create(body, actor))


@router.get("/{profile_id}", response_model=ProfileOut)
def get_profile(profile_id: int, _: Reader, db: DbSession) -> ProfileOut:
    return profile_out(ProfileService(db).get(profile_id))


@router.patch("/{profile_id}", response_model=ProfileOut)
def update_profile(
    profile_id: int, body: ProfileUpdate, actor: Writer, db: DbSession
) -> ProfileOut:
    return profile_out(ProfileService(db).update(profile_id, body, actor))


@router.post("/{profile_id}/set-default", response_model=ProfileOut)
def set_default(profile_id: int, actor: Writer, db: DbSession) -> ProfileOut:
    return profile_out(ProfileService(db).set_default(profile_id, actor))
