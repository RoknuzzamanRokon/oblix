"""Lists supplier adapter contracts available in this OBLIX build."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import require_permission
from app.core.permissions import Perm
from app.schemas.adapter import AdapterOut
from app.services.auth_service import AdminContext
from app.supplier_adapters.registry import all_contracts

router = APIRouter(prefix="/adapters", tags=["admin-adapters"])

Reader = Annotated[AdminContext, Depends(require_permission(Perm.SUPPLIERS_READ))]


@router.get("", response_model=list[AdapterOut])
def list_adapters(_: Reader) -> list[AdapterOut]:
    return [AdapterOut.from_contract(c) for c in all_contracts()]
