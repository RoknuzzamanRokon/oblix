"""Client-facing connection listing (safe metadata only)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.errors import ErrorCode, OblixError
from app.db.models.profile import SupplierApiProfile
from app.repositories.profile_repository import ProfileRepository
from app.repositories.supplier_repository import SupplierRepository
from app.schemas.client_api import ConnectionInfo, ConnectionList
from app.services.client_auth_service import ClientContext
from app.services.profile_service import CLIENT_USABLE, choose_profile
from app.supplier_adapters.registry import get_contract


def _operations(profile: SupplierApiProfile, ctx: ClientContext) -> list[str]:
    contract = get_contract(profile.supplier.slug)
    if contract is None:
        return []
    return [
        op.value
        for op in contract.operations
        if profile.supplier.supports(op.value) and ctx.has_scope(f"ops:{op.value}")
    ]


def _info(profile: SupplierApiProfile, ctx: ClientContext, selected_id: int) -> ConnectionInfo:
    return ConnectionInfo(
        supplier=profile.supplier.slug,
        supplier_name=profile.supplier.supplier_name,
        profile_code=profile.profile_code,
        profile_name=profile.profile_name,
        environment=profile.environment,
        is_default=profile.is_default,
        selected=profile.id == selected_id,
        operations=_operations(profile, ctx),
        nationality=profile.nationality,
    )


class ClientConnectionService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list(self, ctx: ClientContext) -> ConnectionList:
        profiles = [
            p
            for p in ProfileRepository(self.db).list_active_for_client(
                ctx.client_id, ctx.environment
            )
            if p.supplier.is_active
        ]
        by_supplier: dict[int, list[SupplierApiProfile]] = {}
        for p in profiles:
            by_supplier.setdefault(p.supplier_id, []).append(p)
        selected = {
            sid: choose_profile(ps, allowed_statuses=CLIENT_USABLE).id
            for sid, ps in by_supplier.items()
        }
        return ConnectionList(
            client_code=ctx.client.client_code,
            environment=ctx.environment,
            connections=[_info(p, ctx, selected[p.supplier_id]) for p in profiles],
        )

    def get(self, ctx: ClientContext, supplier_slug: str) -> ConnectionInfo:
        supplier = SupplierRepository(self.db).get_by_slug(supplier_slug.lower())
        if supplier is None:
            raise OblixError(ErrorCode.SUPPLIER_NOT_FOUND, "Supplier is not registered.")
        if not supplier.is_active:
            raise OblixError(ErrorCode.SUPPLIER_DISABLED, "This supplier is currently disabled.")
        candidates = ProfileRepository(self.db).candidates(
            client_id=ctx.client_id, supplier_id=supplier.id, environment=ctx.environment
        )
        profile = choose_profile(candidates, allowed_statuses=CLIENT_USABLE)
        return _info(profile, ctx, profile.id)
