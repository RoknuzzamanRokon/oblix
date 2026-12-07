"""Supplier schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.core.operations import SupplierOperation
from app.db.enums import SupplierStatus
from app.schemas.common import Name, UpperCode

# The case is kept as written (eLonghotel); OBLIX matches slugs ignoring case (client URLs,
# adapters, duplicates), so eLonghotel and elonghotel are the same supplier.
Slug = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,98}[A-Za-z0-9])?$"
    ),
]


class CapabilityIn(BaseModel):
    capability_code: SupplierOperation
    is_supported: bool = True
    notes: str | None = Field(default=None, max_length=2000)


class CapabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    capability_code: str
    is_supported: bool
    notes: str | None


class AllowedHostIn(BaseModel):
    host: str = Field(min_length=1, max_length=253)
    note: str | None = Field(default=None, max_length=255)


class AllowedHostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    host: str
    note: str | None


class SupplierCreate(BaseModel):
    supplier_code: UpperCode
    supplier_name: Name
    slug: Slug | None = Field(
        default=None,
        description=(
            "URL/adapter key, case kept as written (matched ignoring case). Defaults to the "
            "code in lower-case."
        ),
    )
    description: str | None = Field(default=None, max_length=5000)
    status: SupplierStatus = SupplierStatus.ACTIVE
    capabilities: list[CapabilityIn] = Field(default_factory=list)
    allowed_hosts: list[AllowedHostIn] = Field(default_factory=list)


class SupplierUpdate(BaseModel):
    """supplier_code and slug are immutable (client URLs and adapters depend on them)."""

    supplier_name: Name | None = None
    description: str | None = Field(default=None, max_length=5000)
    status: SupplierStatus | None = None


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_code: str
    supplier_name: str
    slug: str
    description: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class SupplierDetail(SupplierOut):
    capabilities: list[CapabilityOut]
    allowed_hosts: list[AllowedHostOut]


class SupplierListItem(SupplierOut):
    """List row: the supplier plus adapter and usage facts."""

    adapter_installed: bool
    adapter_name: str | None
    supported_operations: list[str]
    host_count: int
    connection_count: int
    client_count: int
