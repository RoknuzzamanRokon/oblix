"""What an adapter declares about itself. The database stores values; the contract
says which values are required and how operations map to HTTP calls."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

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
class SettingChoice:
    """One allowed value of a setting, with a short description for the dashboard."""

    value: str
    description: str = ""


@dataclass(frozen=True)
class AuthSetting:
    """A non-secret auth_config value the adapter reads, described for the dashboard.

    A required setting has no default: every connection must have its own value (for
    example TravelgateX's access code, which belongs to the client's TravelgateX account,
    not to the supplier). The connection is not ready without it, and the dashboard asks
    for it when the connection is created.
    """

    key: str
    label: str
    description: str = ""
    required: bool = False
    # Full-match regex a value must satisfy, e.g. r"\d+".
    pattern: str | None = None
    # What the adapter uses when an optional setting is not set (shown, not stored).
    default: str | None = None
    # The only values allowed, when set: the dashboard offers them as a list, each with
    # its description, and any other value is refused.
    choices: tuple[SettingChoice, ...] = ()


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
    # Described auth_config keys: label, required or not, format. Also allowed keys.
    auth_settings: tuple[AuthSetting, ...] = ()
    notes: str = ""
    # Connect over IPv4 only: for a supplier that whitelists the server's IPv4 address
    # and refuses the same server over IPv6, which connections otherwise prefer.
    ipv4_only: bool = False

    @property
    def default_auth_type(self) -> AuthType:
        return self.auth_types[0]

    @property
    def config_keys(self) -> tuple[str, ...]:
        """Every auth_config key this adapter understands."""
        keys = list(self.auth_config_keys)
        keys += [s.key for s in self.auth_settings if s.key not in keys]
        return tuple(keys)

    def missing_settings(self, auth_config: Mapping[str, Any]) -> list[str]:
        """Required settings that are not set (or blank) in this auth_config."""
        return [
            s.key
            for s in self.auth_settings
            if s.required and not str(auth_config.get(s.key) or "").strip()
        ]

    def required_credential_keys(self, auth_type: AuthType | str) -> tuple[str, ...]:
        """Adapter-declared keys plus whatever the chosen auth strategy needs."""
        keys = [c.key for c in self.credentials]
        for key in AUTH_REQUIRED_CREDENTIALS.get(AuthType(auth_type), ()):
            if key not in keys:
                keys.append(key)
        return tuple(keys)

    def supports(self, operation: SupplierOperation | str) -> bool:
        return SupplierOperation(operation) in self.operations
