"""Client management."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode, OblixError
from app.db.models.client import Client
from app.repositories.client_repository import ClientRepository
from app.schemas.client import ClientCreate, ClientUpdate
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
