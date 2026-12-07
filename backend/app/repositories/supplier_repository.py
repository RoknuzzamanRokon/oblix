"""Supplier queries."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models.supplier import Supplier


class SupplierRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, supplier_id: int) -> Supplier | None:
        return self.db.get(Supplier, supplier_id)

    def get_by_code(self, code: str) -> Supplier | None:
        return self.db.scalar(select(Supplier).where(Supplier.supplier_code == code))

    def get_by_slug(self, slug: str) -> Supplier | None:
        """The supplier whose slug is `slug`, ignoring case (eLonghotel = elonghotel)."""
        return self.db.scalar(select(Supplier).where(func.lower(Supplier.slug) == slug.lower()))

    def search(
        self, *, search: str | None, status: str | None, offset: int, limit: int
    ) -> tuple[Sequence[Supplier], int]:
        stmt = select(Supplier)
        if search:
            stmt = stmt.where(
                or_(
                    Supplier.supplier_code.icontains(search, autoescape=True),
                    Supplier.supplier_name.icontains(search, autoescape=True),
                    Supplier.slug.icontains(search, autoescape=True),
                )
            )
        if status:
            stmt = stmt.where(Supplier.status == status)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(Supplier.supplier_code).offset(offset).limit(limit)
        ).all()
        return rows, int(total)

    def add(self, supplier: Supplier) -> Supplier:
        self.db.add(supplier)
        self.db.flush()
        return supplier
