"""Client queries."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models.client import Client


class ClientRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, client_id: int) -> Client | None:
        return self.db.get(Client, client_id)

    def get_by_code(self, code: str) -> Client | None:
        return self.db.scalar(select(Client).where(Client.client_code == code))

    def search(
        self, *, search: str | None, status: str | None, offset: int, limit: int
    ) -> tuple[Sequence[Client], int]:
        stmt = select(Client)
        if search:
            stmt = stmt.where(
                or_(
                    Client.client_code.icontains(search, autoescape=True),
                    Client.client_name.icontains(search, autoescape=True),
                )
            )
        if status:
            stmt = stmt.where(Client.status == status)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(stmt.order_by(Client.client_code).offset(offset).limit(limit)).all()
        return rows, int(total)

    def add(self, client: Client) -> Client:
        self.db.add(client)
        self.db.flush()
        return client
