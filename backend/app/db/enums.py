"""String enums stored as VARCHAR (portable; validated in the application layer)."""

from __future__ import annotations

from enum import StrEnum


class AdminStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"


class ClientStatus(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DISABLED = "disabled"


class SupplierStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
