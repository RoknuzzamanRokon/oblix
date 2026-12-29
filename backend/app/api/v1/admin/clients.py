"""Client management API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.db.enums import ClientStatus, Environment
from app.repositories.client_repository import ClientRepository
from app.schemas.client import ClientCreate, ClientListItem, ClientOut, ClientUpdate
from app.schemas.common import Page, PageParams
from app.schemas.traffic import TrafficResponse
from app.services import request_log_service
from app.services.auth_service import AdminContext
from app.services.client_service import ClientService, client_list_items

router = APIRouter(prefix="/clients", tags=["admin-clients"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.CLIENTS_READ))]
Writer = Annotated[AdminContext, Depends(require_permission(Perm.CLIENTS_WRITE))]
Deleter = Annotated[AdminContext, Depends(require_permission(Perm.CLIENTS_DELETE))]


@router.get("", response_model=Page[ClientListItem])
def list_clients(
    _: Reader,
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    search: Annotated[str | None, Query(max_length=100)] = None,
    status_: Annotated[ClientStatus | None, Query(alias="status")] = None,
) -> Page[ClientListItem]:
    rows, total = ClientRepository(db).search(
        search=search,
        status=status_.value if status_ else None,
        offset=page.offset,
        limit=page.page_size,
    )
    return Page[ClientListItem](
        items=client_list_items(db, rows),
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.post("", response_model=ClientOut, status_code=status.HTTP_201_CREATED)
def create_client(body: ClientCreate, actor: Writer, db: DbSession) -> ClientOut:
    return ClientOut.model_validate(ClientService(db).create(body, actor))


@router.get("/{client_id}", response_model=ClientOut)
def get_client(client_id: int, _: Reader, db: DbSession) -> ClientOut:
    return ClientOut.model_validate(ClientService(db).get(client_id))


@router.patch("/{client_id}", response_model=ClientOut)
def update_client(client_id: int, body: ClientUpdate, actor: Writer, db: DbSession) -> ClientOut:
    return ClientOut.model_validate(ClientService(db).update(client_id, body, actor))


@router.delete("/{client_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_client(
    client_id: int,
    actor: Deleter,
    db: DbSession,
    confirm: Annotated[str, Query(max_length=80, description="The client code")],
) -> Response:
    """Super admins only. Deletes a disabled client with its connections, credentials, tokens
    and logs; refused (409) unless the client is disabled."""
    ClientService(db).delete(client_id, confirm, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{client_id}/traffic", response_model=TrafficResponse)
def client_traffic(
    client_id: int,
    _: Reader,
    db: DbSession,
    after_id: Annotated[int | None, Query(ge=0)] = None,
    window_minutes: Annotated[int, Query(ge=5, le=1440)] = 60,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    environment: Environment | None = None,
) -> TrafficResponse:
    """Recent OBLIX API calls made with this client's tokens (no payloads or secrets)."""
    ClientService(db).get(client_id)  # 404 for unknown clients
    return request_log_service.traffic(
        db,
        client_id,
        window_minutes=window_minutes,
        after_id=after_id,
        limit=limit,
        environment=environment.value if environment else None,
    )
