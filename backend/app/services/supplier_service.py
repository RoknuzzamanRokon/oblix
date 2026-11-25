"""Supplier registry management."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ErrorCode, OblixError
from app.core.url_safety import UnsafeUrlError, normalize_allowed_host
from app.db.models.supplier import Supplier, SupplierAllowedHost, SupplierCapability
from app.repositories.supplier_repository import SupplierRepository
from app.schemas.supplier import AllowedHostIn, CapabilityIn, SupplierCreate, SupplierUpdate
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext
from app.services.changes import apply_changes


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
