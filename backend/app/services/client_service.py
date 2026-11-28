"""Client management."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode, OblixError
from app.db.base import utcnow
from app.db.models.client import Client
from app.db.models.profile import SupplierApiProfile
from app.db.models.token import ClientApiToken
from app.repositories.client_repository import ClientRepository
from app.schemas.client import ClientCreate, ClientListItem, ClientOut, ClientUpdate, ClientUsage
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext
from app.services.changes import apply_changes


class ClientService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ClientRepository(db)

    def get(self, client_id: int) -> Client:
        client = self.repo.get(client_id)
        if client is None:
            raise OblixError(ErrorCode.NOT_FOUND, "Client not found.")
        return client

    def create(self, data: ClientCreate, actor: AdminContext) -> Client:
        if self.repo.get_by_code(data.client_code):
            raise OblixError(ErrorCode.CONFLICT, "A client with this code already exists.")
        client = Client(
            client_code=data.client_code,
            client_name=data.client_name,
            description=data.description,
            status=data.status.value,
        )
        try:
            self.repo.add(client)
        except IntegrityError as exc:
            self.db.rollback()
            raise OblixError(ErrorCode.CONFLICT, "A client with this code already exists.") from exc
        audit_service.record(
            self.db,
            AuditAction.CLIENT_CREATED,
            actor=actor,
            client_id=client.id,
            resource_type="client",
            resource_id=client.id,
            metadata={"client_code": client.client_code, "status": client.status},
        )
        self.db.commit()
        return client

    def update(self, client_id: int, data: ClientUpdate, actor: AdminContext) -> Client:
        client = self.get(client_id)
        patch = data.model_dump(exclude_unset=True)
        if "client_name" in patch and patch["client_name"] is None:
            raise OblixError(ErrorCode.VALIDATION_ERROR, "client_name cannot be null.")
        if "status" in patch:
            if patch["status"] is None:
                raise OblixError(ErrorCode.VALIDATION_ERROR, "status cannot be null.")
            patch["status"] = patch["status"].value
        changes = apply_changes(client, patch)
        if changes:
            action = (
                AuditAction.CLIENT_STATUS_CHANGED
                if set(changes) == {"status"}
                else AuditAction.CLIENT_UPDATED
            )
            audit_service.record(
                self.db,
                action,
                actor=actor,
                client_id=client.id,
                resource_type="client",
                resource_id=client.id,
                metadata={"changes": changes},
            )
            self.db.commit()
        return client


def client_list_items(db: Session, clients: Sequence[Client]) -> list[ClientListItem]:
    """Adds connection and active-token counts to each client, in two grouped queries."""
    ids = [c.id for c in clients]
    usage: dict[int, ClientUsage] = {i: ClientUsage() for i in ids}
    if ids:
        for client_id, env, count in db.execute(
            select(SupplierApiProfile.client_id, SupplierApiProfile.environment, func.count())
            .where(SupplierApiProfile.client_id.in_(ids))
            .group_by(SupplierApiProfile.client_id, SupplierApiProfile.environment)
        ).all():
            u = usage[client_id]
            u.connection_count += int(count)
            if env == "production":
                u.production_connection_count += int(count)
        now = utcnow()
        for client_id, active, last_used in db.execute(
            select(
                ClientApiToken.client_id,
                func.count(),
                func.max(ClientApiToken.last_used_at),
            )
            .where(
                ClientApiToken.client_id.in_(ids),
                ClientApiToken.revoked_at.is_(None),
                or_(ClientApiToken.expires_at.is_(None), ClientApiToken.expires_at > now),
            )
            .group_by(ClientApiToken.client_id)
        ).all():
            usage[client_id].active_token_count = int(active)
            usage[client_id].last_used_at = last_used
    return [
        ClientListItem(**ClientOut.model_validate(c).model_dump(), usage=usage[c.id])
        for c in clients
    ]
