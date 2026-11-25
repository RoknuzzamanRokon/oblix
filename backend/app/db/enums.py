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


class ProfileStatus(StrEnum):
    ACTIVE = "active"
    TESTING = "testing"  # usable by admin connection tests only, never by client APIs
    DISABLED = "disabled"


class CredentialType(StrEnum):
    USERNAME = "username"
    PASSWORD = "password"
    API_KEY = "api_key"
    CLIENT_ID = "client_id"
    CLIENT_SECRET = "client_secret"
    TOKEN = "token"
    CERTIFICATE = "certificate"
    SECRET = "secret"
    OTHER = "other"
