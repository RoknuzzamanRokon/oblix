"""Client API token management (admin side)."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.db.base import utcnow
from app.db.enums import Environment
from app.repositories.token_repository import TokenRepository
from app.schemas.common import Page, PageParams
from app.schemas.token import TokenCreate, TokenCreated, TokenOut, TokenRotate
from app.services.auth_service import AdminContext
from app.services.client_service import ClientService
from app.services.token_service import TokenService, token_out

router = APIRouter(tags=["admin-tokens"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.TOKENS_READ))]
Writer = Annotated[AdminContext, Depends(require_permission(Perm.TOKENS_WRITE))]
TokenStatus = Literal["active", "expired", "revoked"]


def _page(
    db: DbSession,
    page: PageParams,
    *,
    client_id: int | None,
    environment: Environment | None,
    active_only: bool,
    token_status: TokenStatus | None = None,
    search: str | None = None,
) -> Page[TokenOut]:
    now = utcnow()
    rows, total = TokenRepository(db).search(
        client_id=client_id,
        environment=environment.value if environment else None,
        active_at=now if active_only else None,
        offset=page.offset,
        limit=page.page_size,
        status=token_status,
        now=now,
        search=search,
    )
    return Page[TokenOut](
        items=[token_out(t, now) for t in rows],
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/tokens", response_model=Page[TokenOut])
def list_tokens(
    _: Reader,
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    client_id: int | None = None,
    environment: Environment | None = None,
    active_only: bool = False,
    status_: Annotated[TokenStatus | None, Query(alias="status")] = None,
    search: Annotated[str | None, Query(max_length=100)] = None,
) -> Page[TokenOut]:
    return _page(
        db,
        page,
        client_id=client_id,
        environment=environment,
        active_only=active_only,
        token_status=status_,
        search=search,
    )


@router.get("/clients/{client_id}/tokens", response_model=Page[TokenOut])
def list_client_tokens(
    client_id: int,
    _: Reader,
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    active_only: bool = False,
) -> Page[TokenOut]:
    ClientService(db).get(client_id)
    return _page(db, page, client_id=client_id, environment=None, active_only=active_only)


@router.post(
    "/clients/{client_id}/tokens",
    response_model=TokenCreated,
    status_code=status.HTTP_201_CREATED,
)
def create_token(
    client_id: int, body: TokenCreate, actor: Writer, db: DbSession, response: Response
) -> TokenCreated:
    token, raw = TokenService(db).create(client_id, body, actor)
    response.headers["Cache-Control"] = "no-store"
    return TokenCreated(token=token_out(token), raw_token=raw)


@router.post("/tokens/{token_id}/revoke", response_model=TokenOut)
def revoke_token(token_id: int, actor: Writer, db: DbSession) -> TokenOut:
    return token_out(TokenService(db).revoke(token_id, actor))


@router.post("/tokens/{token_id}/rotate", response_model=TokenCreated)
def rotate_token(
    token_id: int, actor: Writer, db: DbSession, response: Response, body: TokenRotate | None = None
) -> TokenCreated:
    token, raw = TokenService(db).rotate(token_id, body.expires_in_days if body else None, actor)
    response.headers["Cache-Control"] = "no-store"
    return TokenCreated(token=token_out(token), raw_token=raw)
