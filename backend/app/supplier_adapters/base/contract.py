"""What an adapter declares about itself. The database stores values; the contract
says which values are required and how operations map to HTTP calls."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from app.core.operations import SupplierOperation
from app.db.enums import CredentialType


class AuthType(StrEnum):
    NONE = "none"
    BASIC = "basic"
    API_KEY = "api_key"
    BEARER = "bearer"
    OAUTH2_CLIENT_CREDENTIALS = "oauth2_client_credentials"
    CUSTOM = "custom"


# Credential keys each built-in auth strategy needs.
AUTH_REQUIRED_CREDENTIALS: dict[AuthType, tuple[str, ...]] = {
    AuthType.NONE: (),
    AuthType.BASIC: ("username", "password"),
    AuthType.API_KEY: ("api_key",),
    AuthType.BEARER: ("token",),
    AuthType.OAUTH2_CLIENT_CREDENTIALS: ("client_id", "client_secret"),
    AuthType.CUSTOM: (),
}


@dataclass(frozen=True)
class CredentialRequirement:
    key: str
    credential_type: CredentialType
    description: str = ""


@dataclass(frozen=True)
class OperationSpec:
    default_path: str
    http_method: str = "POST"
    content_type: str = "application/json"
    # For an operation served from another host than the connection's base URL (for
    # example a separate content feed). Still has to be one of the allowed hosts.
    default_base_url: str | None = None


@dataclass(frozen=True)
class AdapterContract:
    slug: str
    display_name: str
    auth_types: tuple[AuthType, ...]
    credentials: tuple[CredentialRequirement, ...] = ()
    operations: dict[SupplierOperation, OperationSpec] = field(default_factory=dict)
    # Non-secret auth_config keys this adapter understands (e.g. "header_name").
    auth_config_keys: tuple[str, ...] = ()
    notes: str = ""
    # Connect over IPv4 only: for a supplier that whitelists the server's IPv4 address
    # and refuses the same server over IPv6, which connections otherwise prefer.
    ipv4_only: bool = False

    @property
    def default_auth_type(self) -> AuthType:
        return self.auth_types[0]

    def required_credential_keys(self, auth_type: AuthType | str) -> tuple[str, ...]:
        """Adapter-declared keys plus whatever the chosen auth strategy needs."""
        keys = [c.key for c in self.credentials]
        for key in AUTH_REQUIRED_CREDENTIALS.get(AuthType(auth_type), ()):
            if key not in keys:
                keys.append(key)
        return tuple(keys)

    def supports(self, operation: SupplierOperation | str) -> bool:
        return SupplierOperation(operation) in self.operations
