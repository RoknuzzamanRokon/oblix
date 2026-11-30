"""TravelgateX authentication and the connection's TravelgateX settings.

Every call carries `Authorization: Apikey <api_key>`. Which supplier the key reaches is
not in the key: the request names the access (Stuba's is 32093), the TravelgateX client
and the supplier context. Those are not secret, so they live in the connection's
auth_config (dashboard > connection > Authentication), with the values
cache-rate-supplier uses as defaults.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

# Credential key stored per connection (dashboard > connection > Credentials).
API_KEY = "api_key"

# auth_config keys, and the values cache-rate-supplier's stuba_rate.py sends.
ACCESS = "access"
CLIENT = "client"
CONTEXT = "context"
CONFIG_DEFAULTS = {ACCESS: "32093", CLIENT: "globaltravel", CONTEXT: "RXML"}


@dataclass(frozen=True)
class TgxSettings:
    access: str
    client: str
    context: str


def authorization_header(secrets: Mapping[str, str]) -> dict[str, str]:
    return {"Authorization": f"Apikey {secrets[API_KEY].strip()}"}


def tgx_settings(auth_config: Mapping[str, Any]) -> TgxSettings:
    def value(key: str) -> str:
        configured = str(auth_config.get(key) or "").strip()
        return configured or CONFIG_DEFAULTS[key]

    return TgxSettings(access=value(ACCESS), client=value(CLIENT), context=value(CONTEXT))
