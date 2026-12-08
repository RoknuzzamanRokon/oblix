"""Supplier registry management."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ErrorCode, OblixError
from app.core.url_safety import UnsafeUrlError, normalize_allowed_host
from app.db.models.profile import SupplierApiProfile
from app.db.models.supplier import Supplier, SupplierAllowedHost, SupplierCapability
from app.repositories.supplier_repository import SupplierRepository
from app.schemas.supplier import (
    AllowedHostIn,
    CapabilityIn,
    SupplierCreate,
    SupplierListItem,
    SupplierOut,
    SupplierUpdate,
)
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext
from app.services.changes import apply_changes
from app.supplier_adapters.registry import get_contract


def _build_capabilities(items: list[CapabilityIn]) -> list[SupplierCapability]:
    seen: set[str] = set()
    result: list[SupplierCapability] = []
    for item in items:
        code = item.capability_code.value
        if code in seen:
            raise OblixError(ErrorCode.VALIDATION_ERROR, f"Duplicate capability: {code}.")
        seen.add(code)
        result.append(
            SupplierCapability(
                capability_code=code, is_supported=item.is_supported, notes=item.notes
            )
        )
    return result


def _build_hosts(items: list[AllowedHostIn]) -> list[SupplierAllowedHost]:
    allow_loopback = not get_settings().is_production
    seen: set[str] = set()
    result: list[SupplierAllowedHost] = []
    for item in items:
        try:
            host = normalize_allowed_host(item.host, allow_loopback=allow_loopback)
        except UnsafeUrlError as exc:
            raise OblixError(ErrorCode.VALIDATION_ERROR, str(exc)) from exc
        if host in seen:
            raise OblixError(ErrorCode.VALIDATION_ERROR, f"Duplicate host: {host}.")
        seen.add(host)
        result.append(SupplierAllowedHost(host=host, note=item.note))
    return result


class SupplierService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = SupplierRepository(db)

    def get(self, supplier_id: int) -> Supplier:
        supplier = self.repo.get(supplier_id)
        if supplier is None:
            raise OblixError(ErrorCode.NOT_FOUND, "Supplier not found.")
        return supplier

    def create(self, data: SupplierCreate, actor: AdminContext) -> Supplier:
        slug = data.slug or data.supplier_code.lower().replace("_", "-")
        if self.repo.get_by_code(data.supplier_code):
            raise OblixError(ErrorCode.CONFLICT, "A supplier with this code already exists.")
        if self.repo.get_by_slug(slug):
            raise OblixError(ErrorCode.CONFLICT, "A supplier with this slug already exists.")
        supplier = Supplier(
            supplier_code=data.supplier_code,
            supplier_name=data.supplier_name,
            slug=slug,
            description=data.description,
            status=data.status.value,
        )
        supplier.capabilities = _build_capabilities(data.capabilities)
        supplier.allowed_hosts = _build_hosts(data.allowed_hosts)
        try:
            self.repo.add(supplier)
        except IntegrityError as exc:
            self.db.rollback()
            raise OblixError(ErrorCode.CONFLICT, "Supplier code or slug already exists.") from exc
        audit_service.record(
            self.db,
            AuditAction.SUPPLIER_CREATED,
            actor=actor,
            resource_type="supplier",
            resource_id=supplier.id,
            metadata={
                "supplier_code": supplier.supplier_code,
                "slug": supplier.slug,
                "capabilities": [c.capability_code for c in supplier.capabilities],
                "allowed_hosts": [h.host for h in supplier.allowed_hosts],
            },
        )
        self.db.commit()
        self.db.refresh(supplier)
        return supplier

    def update(self, supplier_id: int, data: SupplierUpdate, actor: AdminContext) -> Supplier:
        supplier = self.get(supplier_id)
        patch = data.model_dump(exclude_unset=True)
        for field in ("supplier_name", "status"):
            if field in patch and patch[field] is None:
                raise OblixError(ErrorCode.VALIDATION_ERROR, f"{field} cannot be null.")
        if "status" in patch:
            patch["status"] = patch["status"].value
        changes = apply_changes(supplier, patch)
        if changes:
            action = (
                AuditAction.SUPPLIER_STATUS_CHANGED
                if set(changes) == {"status"}
                else AuditAction.SUPPLIER_UPDATED
            )
            audit_service.record(
                self.db,
                action,
                actor=actor,
                resource_type="supplier",
                resource_id=supplier.id,
                metadata={"changes": changes},
            )
            self.db.commit()
        self.db.refresh(supplier)
        return supplier

    def replace_capabilities(
        self, supplier_id: int, items: list[CapabilityIn], actor: AdminContext
    ) -> Supplier:
        supplier = self.get(supplier_id)
        before = {c.capability_code: c.is_supported for c in supplier.capabilities}
        supplier.capabilities.clear()
        self.db.flush()
        supplier.capabilities.extend(_build_capabilities(items))
        after = {c.capability_code: c.is_supported for c in supplier.capabilities}
        audit_service.record(
            self.db,
            AuditAction.SUPPLIER_CAPABILITIES_UPDATED,
            actor=actor,
            resource_type="supplier",
            resource_id=supplier.id,
            metadata={"before": before, "after": after},
        )
        self.db.commit()
        self.db.refresh(supplier)
        return supplier

    def replace_allowed_hosts(
        self, supplier_id: int, items: list[AllowedHostIn], actor: AdminContext
    ) -> Supplier:
        supplier = self.get(supplier_id)
        new_hosts = _build_hosts(items)
        before = [h.host for h in supplier.allowed_hosts]
        supplier.allowed_hosts.clear()
        self.db.flush()
        supplier.allowed_hosts.extend(new_hosts)
        audit_service.record(
            self.db,
            AuditAction.SUPPLIER_ALLOWED_HOSTS_UPDATED,
            actor=actor,
            resource_type="supplier",
            resource_id=supplier.id,
            metadata={"before": before, "after": [h.host for h in new_hosts]},
        )
        self.db.commit()
        self.db.refresh(supplier)
        return supplier

    def delete(self, supplier_id: int, actor: AdminContext) -> None:
        """Delete a supplier entered by mistake (a wrong slug cannot be edited), with its
        capabilities and allowed hosts. A supplier with connections is refused: they hold
        clients' credentials; disable it instead. Request logs keep the slug as text."""
        supplier = self.get(supplier_id)
        connections = list(
            self.db.scalars(
                select(SupplierApiProfile.profile_code)
                .where(SupplierApiProfile.supplier_id == supplier.id)
                .order_by(SupplierApiProfile.profile_code)
            )
        )
        if connections:
            shown = ", ".join(connections[:5])
            if len(connections) > 5:
                shown += f" and {len(connections) - 5} more"
            raise OblixError(
                ErrorCode.CONFLICT,
                f"Supplier {supplier.slug} has {len(connections)} connection(s) ({shown}). "
                "A supplier with connections cannot be deleted; disable it instead.",
                details={"connections": connections},
            )
        audit_service.record(
            self.db,
            AuditAction.SUPPLIER_DELETED,
            actor=actor,
            resource_type="supplier",
            resource_id=supplier.id,
            metadata={
                "supplier_code": supplier.supplier_code,
                "supplier_name": supplier.supplier_name,
                "slug": supplier.slug,
                "status": supplier.status,
                "capabilities": [c.capability_code for c in supplier.capabilities],
                "allowed_hosts": [h.host for h in supplier.allowed_hosts],
            },
        )
        self.db.delete(supplier)
        self.db.commit()


def supplier_list_items(db: Session, suppliers: Sequence[Supplier]) -> list[SupplierListItem]:
    """Adds adapter status, host count and connection/client counts in one grouped query."""
    ids = [s.id for s in suppliers]
    usage: dict[int, tuple[int, int]] = {}
    if ids:
        for supplier_id, connections, clients in db.execute(
            select(
                SupplierApiProfile.supplier_id,
                func.count(),
                func.count(func.distinct(SupplierApiProfile.client_id)),
            )
            .where(SupplierApiProfile.supplier_id.in_(ids))
            .group_by(SupplierApiProfile.supplier_id)
        ).all():
            usage[supplier_id] = (int(connections), int(clients))
    items: list[SupplierListItem] = []
    for sup in suppliers:
        contract = get_contract(sup.slug)
        connections, clients = usage.get(sup.id, (0, 0))
        supported = [c.capability_code for c in sup.capabilities if c.is_supported]
        items.append(
            SupplierListItem(
                **SupplierOut.model_validate(sup).model_dump(),
                adapter_installed=contract is not None,
                adapter_name=contract.display_name if contract else None,
                supported_operations=supported,
                host_count=len(sup.allowed_hosts),
                connection_count=connections,
                client_count=clients,
            )
        )
    return items
