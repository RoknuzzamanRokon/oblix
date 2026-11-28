"""Client API token queries."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models.token import ClientApiToken


class TokenRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, token_id: int) -> ClientApiToken | None:
        return self.db.get(ClientApiToken, token_id)

    def get_by_hash(self, token_hash: str) -> ClientApiToken | None:
        return self.db.scalar(select(ClientApiToken).where(ClientApiToken.token_hash == token_hash))

    def search(
        self,
        *,
        client_id: int | None,
        environment: str | None,
        active_at: datetime | None,
        offset: int,
        limit: int,
        status: str | None = None,
        now: datetime | None = None,
        search: str | None = None,
    ) -> tuple[Sequence[ClientApiToken], int]:
        stmt = select(ClientApiToken)
        if search:
            stmt = stmt.where(
                or_(
                    ClientApiToken.token_name.icontains(search, autoescape=True),
                    ClientApiToken.token_prefix.icontains(search, autoescape=True),
                )
            )
        if status and now is not None:
            if status == "revoked":
                stmt = stmt.where(ClientApiToken.revoked_at.is_not(None))
            elif status == "expired":
                stmt = stmt.where(
                    ClientApiToken.revoked_at.is_(None),
                    ClientApiToken.expires_at.is_not(None),
                    ClientApiToken.expires_at <= now,
                )
            else:
                active_at = now
        if client_id is not None:
            stmt = stmt.where(ClientApiToken.client_id == client_id)
        if environment:
            stmt = stmt.where(ClientApiToken.environment == environment)
        if active_at is not None:
            stmt = stmt.where(
                ClientApiToken.revoked_at.is_(None),
                or_(ClientApiToken.expires_at.is_(None), ClientApiToken.expires_at > active_at),
            )
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(ClientApiToken.created_at.desc(), ClientApiToken.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return rows, int(total)

    def add(self, token: ClientApiToken) -> ClientApiToken:
        self.db.add(token)
        self.db.flush()
        return token
