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


class Environment(StrEnum):
    SANDBOX = "sandbox"
    PRODUCTION = "production"


class ClientScope(StrEnum):
    """Scopes granted to client API tokens."""

    CONNECTIONS_READ = "connections:read"
    SEARCH = "ops:search"
    AVAILABILITY = "ops:availability"
    BOOKING = "ops:booking"
    CANCEL = "ops:cancel"
    CONTENT = "ops:content"

    @classmethod
    def for_operation(cls, operation: str) -> ClientScope:
        return cls(f"ops:{operation}")
