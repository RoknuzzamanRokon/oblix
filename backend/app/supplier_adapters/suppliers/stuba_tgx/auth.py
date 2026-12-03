"""TravelgateX authentication and the connection's TravelgateX settings.

Every call carries `Authorization: Apikey <api_key>`. Which supplier the key reaches is
not in the key: the request names the access, the TravelgateX client and the supplier
context. They are not secret, so they live in the connection's auth_config (dashboard >
connection > Authentication).

The access and the client belong to the client's own TravelgateX account (TravelgateX
gives each account its own access code per supplier), so each connection must set them:
they have no default, and a connection without them is not ready. The context is Stuba's
code inside TravelgateX, the same for every account, so it has a default.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.supplier_adapters.base.contract import AuthSetting

# Credential key stored per connection (dashboard > connection > Credentials).
API_KEY = "api_key"

# auth_config keys.
ACCESS = "access"
CLIENT = "client"
CONTEXT = "context"
CONTEXT_DEFAULT = "RXML"

SETTINGS = (
    AuthSetting(
        ACCESS,
        "TGX access",
        "The access code TravelgateX gave this account for Stuba (Supplier ID in TGX), e.g. 32093.",
        required=True,
        pattern=r"\d{1,20}",
    ),
    AuthSetting(
        CLIENT,
        "TGX client",
        "The TravelgateX client of this account (search settings), e.g. globaltravel.",
        required=True,
        pattern=r"[A-Za-z0-9_.-]{1,100}",
    ),
    AuthSetting(
        CONTEXT,
        "TGX context",
        "Stuba's supplier code in TravelgateX. Leave empty for the default.",
        pattern=r"[A-Za-z0-9_.-]{1,100}",
        default=CONTEXT_DEFAULT,
    ),
)


@dataclass(frozen=True)
class TgxSettings:
    access: str
    client: str
    context: str


def authorization_header(secrets: Mapping[str, str]) -> dict[str, str]:
    return {"Authorization": f"Apikey {secrets[API_KEY].strip()}"}


def tgx_settings(auth_config: Mapping[str, Any]) -> TgxSettings:
    """The connection's settings. OBLIX checks the required ones before a call reaches
    the adapter (resolver: missing_settings), so access and client are set here."""

    def value(key: str) -> str:
        return str(auth_config.get(key) or "").strip()

    return TgxSettings(
        access=value(ACCESS), client=value(CLIENT), context=value(CONTEXT) or CONTEXT_DEFAULT
    )
