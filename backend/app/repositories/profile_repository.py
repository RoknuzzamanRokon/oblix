"""Connection profile queries, including client-scoped resolution."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.enums import ProfileStatus
from app.db.models.profile import SupplierApiProfile


@dataclass(frozen=True)
class ProfileFilter:
    client_id: int | None = None
    supplier_id: int | None = None
    environment: str | None = None
    status: str | None = None
    search: str | None = None


class ProfileRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, profile_id: int) -> SupplierApiProfile | None:
        return self.db.get(SupplierApiProfile, profile_id)

    def get_by_code(self, client_id: int, code: str) -> SupplierApiProfile | None:
        return self.db.scalar(
            select(SupplierApiProfile).where(
                SupplierApiProfile.client_id == client_id, SupplierApiProfile.profile_code == code
            )
        )

    def get_by_default_key(self, key: str) -> SupplierApiProfile | None:
        return self.db.scalar(
            select(SupplierApiProfile).where(SupplierApiProfile.default_key == key)
        )

    def search(
        self, f: ProfileFilter, *, offset: int, limit: int
    ) -> tuple[Sequence[SupplierApiProfile], int]:
        stmt = select(SupplierApiProfile)
        if f.client_id is not None:
            stmt = stmt.where(SupplierApiProfile.client_id == f.client_id)
        if f.supplier_id is not None:
            stmt = stmt.where(SupplierApiProfile.supplier_id == f.supplier_id)
        if f.environment:
            stmt = stmt.where(SupplierApiProfile.environment == f.environment)
        if f.status:
            stmt = stmt.where(SupplierApiProfile.status == f.status)
        if f.search:
            stmt = stmt.where(
                or_(
                    SupplierApiProfile.profile_code.icontains(f.search, autoescape=True),
                    SupplierApiProfile.profile_name.icontains(f.search, autoescape=True),
                )
            )
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(
                SupplierApiProfile.client_id,
                SupplierApiProfile.supplier_id,
                SupplierApiProfile.environment,
                SupplierApiProfile.priority,
                SupplierApiProfile.id,
            )
            .offset(offset)
            .limit(limit)
        ).all()
        return rows, int(total)

    def candidates(
        self, *, client_id: int, supplier_id: int, environment: str
    ) -> Sequence[SupplierApiProfile]:
        """Every profile of THIS client for the supplier/environment (any status).

        The client_id filter is the tenant-isolation boundary: callers must pass the id
        from the authenticated token, never a value from the request.
        """
        return self.db.scalars(
            select(SupplierApiProfile)
            .where(
                SupplierApiProfile.client_id == client_id,
                SupplierApiProfile.supplier_id == supplier_id,
                SupplierApiProfile.environment == environment,
            )
            .order_by(SupplierApiProfile.priority, SupplierApiProfile.id)
        ).all()

    def list_active_for_client(
        self, client_id: int, environment: str
    ) -> Sequence[SupplierApiProfile]:
        return self.db.scalars(
            select(SupplierApiProfile)
            .where(
                SupplierApiProfile.client_id == client_id,
                SupplierApiProfile.environment == environment,
                SupplierApiProfile.status == ProfileStatus.ACTIVE.value,
            )
            .order_by(SupplierApiProfile.supplier_id, SupplierApiProfile.priority)
        ).all()

    def add(self, profile: SupplierApiProfile) -> SupplierApiProfile:
        self.db.add(profile)
        self.db.flush()
        return profile
