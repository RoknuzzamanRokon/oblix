"""Supplier registry API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import DbSession, require_permission
from app.core.permissions import Perm
from app.db.enums import SupplierStatus
from app.repositories.supplier_repository import SupplierRepository
from app.schemas.common import Page, PageParams
from app.schemas.supplier import (
    AllowedHostIn,
    CapabilityIn,
    SupplierCreate,
    SupplierDetail,
    SupplierListItem,
    SupplierUpdate,
)
from app.services.auth_service import AdminContext
from app.services.supplier_service import SupplierService, supplier_list_items

router = APIRouter(prefix="/suppliers", tags=["admin-suppliers"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.SUPPLIERS_READ))]
Writer = Annotated[AdminContext, Depends(require_permission(Perm.SUPPLIERS_WRITE))]
Deleter = Annotated[AdminContext, Depends(require_permission(Perm.SUPPLIERS_DELETE))]


@router.get("", response_model=Page[SupplierListItem])
def list_suppliers(
    _: Reader,
    db: DbSession,
    page: Annotated[PageParams, Depends()],
    search: Annotated[str | None, Query(max_length=100)] = None,
    status_: Annotated[SupplierStatus | None, Query(alias="status")] = None,
) -> Page[SupplierListItem]:
    rows, total = SupplierRepository(db).search(
        search=search,
        status=status_.value if status_ else None,
        offset=page.offset,
        limit=page.page_size,
    )
    return Page[SupplierListItem](
        items=supplier_list_items(db, rows),
        total=total,
        page=page.page,
        page_size=page.page_size,
    )


@router.post("", response_model=SupplierDetail, status_code=status.HTTP_201_CREATED)
def create_supplier(body: SupplierCreate, actor: Writer, db: DbSession) -> SupplierDetail:
    return SupplierDetail.model_validate(SupplierService(db).create(body, actor))


@router.get("/{supplier_id}", response_model=SupplierDetail)
def get_supplier(supplier_id: int, _: Reader, db: DbSession) -> SupplierDetail:
    return SupplierDetail.model_validate(SupplierService(db).get(supplier_id))


@router.patch("/{supplier_id}", response_model=SupplierDetail)
def update_supplier(
    supplier_id: int, body: SupplierUpdate, actor: Writer, db: DbSession
) -> SupplierDetail:
    return SupplierDetail.model_validate(SupplierService(db).update(supplier_id, body, actor))


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(supplier_id: int, actor: Deleter, db: DbSession) -> Response:
    """Super admins only; refused (409) while the supplier has connections."""
    SupplierService(db).delete(supplier_id, actor)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{supplier_id}/capabilities", response_model=SupplierDetail)
def replace_capabilities(
    supplier_id: int, body: list[CapabilityIn], actor: Writer, db: DbSession
) -> SupplierDetail:
    supplier = SupplierService(db).replace_capabilities(supplier_id, body, actor)
    return SupplierDetail.model_validate(supplier)


@router.put("/{supplier_id}/allowed-hosts", response_model=SupplierDetail)
def replace_allowed_hosts(
    supplier_id: int, body: list[AllowedHostIn], actor: Writer, db: DbSession
) -> SupplierDetail:
    supplier = SupplierService(db).replace_allowed_hosts(supplier_id, body, actor)
    return SupplierDetail.model_validate(supplier)
