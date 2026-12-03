"""Connection profile management and selection."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ErrorCode, OblixError
from app.core.url_safety import UnsafeUrlError, validate_base_url
from app.db.enums import ProfileStatus
from app.db.models.connection_config import SupplierAuthConfig
from app.db.models.profile import SupplierApiProfile, default_key_for
from app.db.models.supplier import Supplier
from app.repositories.client_repository import ClientRepository
from app.repositories.profile_repository import ProfileRepository
from app.repositories.supplier_repository import SupplierRepository
from app.schemas.profile import (
    LastTest,
    ProfileCreate,
    ProfileListItem,
    ProfileOut,
    ProfileUpdate,
    ReadinessSummary,
)
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext
from app.services.changes import apply_changes
from app.services.connection_config_service import checked_auth_config
from app.supplier_adapters.registry import get_contract


def profile_out(p: SupplierApiProfile) -> ProfileOut:
    return ProfileOut(
        id=p.id,
        client_id=p.client_id,
        client_code=p.client.client_code,
        client_name=p.client.client_name,
        supplier_id=p.supplier_id,
        supplier_code=p.supplier.supplier_code,
        supplier_name=p.supplier.supplier_name,
        supplier_slug=p.supplier.slug,
        profile_code=p.profile_code,
        profile_name=p.profile_name,
        environment=p.environment,
        status=p.status,
        priority=p.priority,
        is_default=p.is_default,
        base_url=p.base_url,
        timeout_seconds=p.timeout_seconds,
        retry_limit=p.retry_limit,
        nationality=p.nationality,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def profile_list_items(
    db: Session, profiles: Sequence[SupplierApiProfile]
) -> list[ProfileListItem]:
    """List rows with a readiness summary and the latest connection test."""
    from app.db.models.connection_test import ConnectionTestLog
    from app.services.connection_config_service import ConnectionConfigService

    ids = [p.id for p in profiles]
    last: dict[int, ConnectionTestLog] = {}
    if ids:
        latest = (
            select(func.max(ConnectionTestLog.id))
            .where(ConnectionTestLog.profile_id.in_(ids))
            .group_by(ConnectionTestLog.profile_id)
        )
        for row in db.scalars(select(ConnectionTestLog).where(ConnectionTestLog.id.in_(latest))):
            last[row.profile_id] = row

    config = ConnectionConfigService(db)
    items: list[ProfileListItem] = []
    for p in profiles:
        report = config.report(p)
        if not report.adapter_available:
            label = "No adapter"
        elif not p.client.is_active:
            label = "Client not active"
        elif not p.supplier.is_active:
            label = "Supplier disabled"
        elif report.ready:
            label = "Ready"
        else:
            n = len(report.problems)
            label = f"{n} issue" if n == 1 else f"{n} issues"
        log = last.get(p.id)
        items.append(
            ProfileListItem(
                **profile_out(p).model_dump(),
                readiness=ReadinessSummary(
                    ready=report.ready, label=label, issues=len(report.problems)
                ),
                last_test=LastTest(
                    status=log.status,
                    error_code=log.error_code,
                    latency_ms=log.latency_ms,
                    tested_at=log.tested_at,
                )
                if log
                else None,
            )
        )
    return items


def choose_profile(
    candidates: Sequence[SupplierApiProfile], *, allowed_statuses: frozenset[str]
) -> SupplierApiProfile:
    """Pick the profile to use from one client's candidates.

    Order: the default profile if usable, otherwise the usable profile with the lowest
    priority number (then lowest id).
    """
    if not candidates:
        raise OblixError(
            ErrorCode.SUPPLIER_CONNECTION_NOT_CONFIGURED,
            "The requested supplier connection is not configured for this client.",
        )
    usable = [p for p in candidates if p.status in allowed_statuses]
    if not usable:
        raise OblixError(
            ErrorCode.SUPPLIER_CONNECTION_DISABLED,
            "The supplier connection for this client is disabled.",
        )
    for profile in usable:
        if profile.is_default:
            return profile
    return sorted(usable, key=lambda p: (p.priority, p.id))[0]


CLIENT_USABLE = frozenset({ProfileStatus.ACTIVE.value})

# Settings a PATCH may set to null (clears them); every other field needs a value.
CLEARABLE = frozenset({"base_url", "nationality"})


def checked_base_url(url: str | None, supplier: Supplier) -> str | None:
    if url is None or not url.strip():
        return None
    try:
        return validate_base_url(
            url,
            [h.host for h in supplier.allowed_hosts],
            allow_loopback=not get_settings().is_production,
        )
    except UnsafeUrlError as exc:
        raise OblixError(ErrorCode.VALIDATION_ERROR, f"base_url: {exc}") from exc


class ProfileService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = ProfileRepository(db)

    def get(self, profile_id: int) -> SupplierApiProfile:
        profile = self.repo.get(profile_id)
        if profile is None:
            raise OblixError(ErrorCode.NOT_FOUND, "Connection profile not found.")
        return profile

    def create(self, data: ProfileCreate, actor: AdminContext) -> SupplierApiProfile:
        client = ClientRepository(self.db).get(data.client_id)
        if client is None:
            raise OblixError(ErrorCode.VALIDATION_ERROR, "Client does not exist.")
        supplier = SupplierRepository(self.db).get(data.supplier_id)
        if supplier is None:
            raise OblixError(ErrorCode.VALIDATION_ERROR, "Supplier does not exist.")
        if self.repo.get_by_code(client.id, data.profile_code):
            raise OblixError(
                ErrorCode.CONFLICT, "This client already has a profile with this code."
            )

        auth_config = self._initial_auth_config(supplier, data)

        env = data.environment.value
        key = default_key_for(client.id, supplier.id, env)
        existing_default = self.repo.get_by_default_key(key)
        make_default = data.is_default if data.is_default is not None else existing_default is None
        if make_default and existing_default is not None:
            existing_default.default_key = None
            self.db.flush()

        profile = SupplierApiProfile(
            client_id=client.id,
            supplier_id=supplier.id,
            profile_code=data.profile_code,
            profile_name=data.profile_name,
            environment=env,
            status=data.status.value,
            priority=data.priority,
            default_key=key if make_default else None,
            base_url=checked_base_url(data.base_url, supplier),
            timeout_seconds=data.timeout_seconds,
            retry_limit=data.retry_limit,
            nationality=data.nationality,
        )
        try:
            self.repo.add(profile)
        except IntegrityError as exc:
            self.db.rollback()
            raise OblixError(ErrorCode.CONFLICT, "Profile conflicts with an existing one.") from exc
        if auth_config is not None:
            self.db.add(
                SupplierAuthConfig(
                    profile_id=profile.id,
                    auth_type=auth_config[0],
                    auth_config=auth_config[1] or None,
                )
            )
        audit_service.record(
            self.db,
            AuditAction.PROFILE_CREATED,
            actor=actor,
            client_id=client.id,
            resource_type="profile",
            resource_id=profile.id,
            metadata={
                "profile_code": profile.profile_code,
                "supplier": supplier.supplier_code,
                "environment": env,
                "status": profile.status,
                "is_default": profile.is_default,
                "nationality": profile.nationality,
                "auth_config_keys": sorted(auth_config[1]) if auth_config else [],
            },
        )
        self.db.commit()
        return profile

    @staticmethod
    def _initial_auth_config(
        supplier: Supplier, data: ProfileCreate
    ) -> tuple[str, dict[str, Any]] | None:
        """(auth type, auth_config) to save with a new profile, or None for none.

        A supplier whose adapter has required settings (e.g. TravelgateX's access) gets
        them now, so the connection is never created without them.
        """
        contract = get_contract(supplier.slug)
        if contract is None:
            if data.auth_config:
                raise OblixError(
                    ErrorCode.VALIDATION_ERROR,
                    f"No adapter is installed for supplier '{supplier.slug}', so it has no "
                    "authentication settings.",
                )
            return None
        if data.auth_config is None and not contract.auth_settings:
            return None
        auth_type = contract.default_auth_type
        cleaned = checked_auth_config(contract, auth_type, data.auth_config or {})
        return (auth_type.value, cleaned) if cleaned else None

    def update(
        self, profile_id: int, data: ProfileUpdate, actor: AdminContext
    ) -> SupplierApiProfile:
        profile = self.get(profile_id)
        patch = data.model_dump(exclude_unset=True)
        if "base_url" in patch:
            patch["base_url"] = checked_base_url(patch["base_url"], profile.supplier)
        for field, value in list(patch.items()):
            if value is None and field not in CLEARABLE:
                raise OblixError(ErrorCode.VALIDATION_ERROR, f"{field} cannot be null.")
        if "status" in patch:
            patch["status"] = patch["status"].value
        changes = apply_changes(profile, patch)
        if changes:
            action = (
                AuditAction.PROFILE_STATUS_CHANGED
                if set(changes) == {"status"}
                else AuditAction.PROFILE_UPDATED
            )
            audit_service.record(
                self.db,
                action,
                actor=actor,
                client_id=profile.client_id,
                resource_type="profile",
                resource_id=profile.id,
                metadata={"changes": changes},
            )
            self.db.commit()
        return profile

    def set_default(self, profile_id: int, actor: AdminContext) -> SupplierApiProfile:
        profile = self.get(profile_id)
        if profile.status == ProfileStatus.DISABLED.value:
            raise OblixError(
                ErrorCode.VALIDATION_ERROR, "A disabled profile cannot be the default."
            )
        if profile.is_default:
            return profile
        key = default_key_for(profile.client_id, profile.supplier_id, profile.environment)
        previous = self.repo.get_by_default_key(key)
        if previous is not None:
            previous.default_key = None
            self.db.flush()
        profile.default_key = key
        audit_service.record(
            self.db,
            AuditAction.PROFILE_DEFAULT_SET,
            actor=actor,
            client_id=profile.client_id,
            resource_type="profile",
            resource_id=profile.id,
            metadata={"previous_default_id": previous.id if previous else None},
        )
        self.db.commit()
        return profile
