"""Client API token issuance, revocation and rotation (admin side)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ErrorCode, OblixError
from app.core.tokens import generate_token, hash_token
from app.db.base import utcnow
from app.db.enums import ClientStatus
from app.db.models.token import ClientApiToken
from app.repositories.client_repository import ClientRepository
from app.repositories.token_repository import TokenRepository
from app.schemas.token import TokenCreate, TokenOut
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext


def token_out(token: ClientApiToken, now: datetime | None = None) -> TokenOut:
    return TokenOut(
        id=token.id,
        client_id=token.client_id,
        client_code=token.client.client_code,
        token_name=token.token_name,
        token_prefix=token.token_prefix,
        display_prefix=token.display_prefix,
        environment=token.environment,
        scopes=list(token.scopes or []),
        status=token.status_at(now or utcnow()),
        expires_at=token.expires_at,
        last_used_at=token.last_used_at,
        revoked_at=token.revoked_at,
        rotated_from_id=token.rotated_from_id,
        created_at=token.created_at,
    )


class TokenService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = TokenRepository(db)

    def get(self, token_id: int) -> ClientApiToken:
        token = self.repo.get(token_id)
        if token is None:
            raise OblixError(ErrorCode.NOT_FOUND, "Token not found.")
        return token

    def _expiry(self, now: datetime, days: int | None, never: bool) -> datetime | None:
        if never:
            return None
        return now + timedelta(days=days or get_settings().token_default_expiry_days)

    def _issue(
        self,
        *,
        client_id: int,
        name: str,
        environment: str,
        scopes: list[str],
        expires_at: datetime | None,
        actor: AdminContext,
        rotated_from_id: int | None = None,
    ) -> tuple[ClientApiToken, str]:
        generated = generate_token(environment)
        token = ClientApiToken(
            client_id=client_id,
            token_name=name,
            token_prefix=generated.prefix,
            token_hash=hash_token(generated.raw),
            environment=environment,
            scopes=sorted(set(scopes)),
            expires_at=expires_at,
            created_by=actor.admin.id,
            rotated_from_id=rotated_from_id,
            created_at=utcnow(),
        )
        self.repo.add(token)
        return token, generated.raw

    def create(
        self, client_id: int, data: TokenCreate, actor: AdminContext
    ) -> tuple[ClientApiToken, str]:
        client = ClientRepository(self.db).get(client_id)
        if client is None:
            raise OblixError(ErrorCode.NOT_FOUND, "Client not found.")
        if client.status == ClientStatus.DISABLED.value:
            raise OblixError(
                ErrorCode.VALIDATION_ERROR, "Cannot issue tokens for a disabled client."
            )
        now = utcnow()
        token, raw = self._issue(
            client_id=client.id,
            name=data.token_name,
            environment=data.environment.value,
            scopes=[s.value for s in data.scopes],
            expires_at=self._expiry(now, data.expires_in_days, data.never_expires),
            actor=actor,
        )
        audit_service.record(
            self.db,
            AuditAction.TOKEN_CREATED,
            actor=actor,
            client_id=client.id,
            resource_type="client_api_token",
            resource_id=token.id,
            metadata={
                "name": token.token_name,
                "prefix": token.display_prefix,
                "environment": token.environment,
                "scopes": token.scopes,
                "expires_at": token.expires_at,
            },
        )
        self.db.commit()
        return token, raw

    def revoke(self, token_id: int, actor: AdminContext) -> ClientApiToken:
        token = self.get(token_id)
        if token.revoked_at is None:
            token.revoked_at = utcnow()
            token.revoked_by = actor.admin.id
            audit_service.record(
                self.db,
                AuditAction.TOKEN_REVOKED,
                actor=actor,
                client_id=token.client_id,
                resource_type="client_api_token",
                resource_id=token.id,
                metadata={"prefix": token.display_prefix},
            )
            self.db.commit()
        return token

    def rotate(
        self, token_id: int, expires_in_days: int | None, actor: AdminContext
    ) -> tuple[ClientApiToken, str]:
        old = self.get(token_id)
        if old.revoked_at is not None:
            raise OblixError(ErrorCode.CONFLICT, "A revoked token cannot be rotated.")
        if old.client.status == ClientStatus.DISABLED.value:
            raise OblixError(
                ErrorCode.VALIDATION_ERROR, "Cannot issue tokens for a disabled client."
            )
        now = utcnow()
        never = old.expires_at is None and expires_in_days is None
        new, raw = self._issue(
            client_id=old.client_id,
            name=old.token_name,
            environment=old.environment,
            scopes=list(old.scopes or []),
            expires_at=self._expiry(now, expires_in_days, never),
            actor=actor,
            rotated_from_id=old.id,
        )
        old.revoked_at = now
        old.revoked_by = actor.admin.id
        audit_service.record(
            self.db,
            AuditAction.TOKEN_ROTATED,
            actor=actor,
            client_id=old.client_id,
            resource_type="client_api_token",
            resource_id=new.id,
            metadata={"old_prefix": old.display_prefix, "new_prefix": new.display_prefix},
        )
        self.db.commit()
        return new, raw
