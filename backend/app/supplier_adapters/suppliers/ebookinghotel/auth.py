"""eBookingCenter OAuth2 tokens (client credentials, client authenticated with HTTP Basic).

    POST {base}/tbs/reseller/oauth2/token
    Authorization: Basic base64(<username>:<password>)
    grant_type=client_credentials&scope=read:hotels-search

OBLIX's built-in OAuth2 strategy sends the client ID and secret in the form body, which
eBookingCenter is not known to accept, so this adapter fetches its own tokens, as
cache-rate-supplier's ebookinghotel_rate.py does. Tokens are kept in memory per
connection, credentials and scope (a credential change means a new token), renewed five
minutes before they expire, and never logged or returned to clients.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import time
from dataclasses import dataclass

from app.supplier_adapters.base.adapter import http_error
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp

# Credential keys stored per connection (dashboard > connection > Credentials).
USERNAME = "username"
PASSWORD = "password"

TOKEN_PATH = "/tbs/reseller/oauth2/token"
SEARCH_SCOPE = "read:hotels-search"
REFRESH_MARGIN_SECONDS = 300


@dataclass
class _Token:
    value: str
    expires_at: float


def _basic(connection: ResolvedConnection) -> str:
    raw = f"{connection.secrets[USERNAME].strip()}:{connection.secrets[PASSWORD]}"
    return "Basic " + base64.b64encode(raw.encode()).decode()


async def _fetch(connection: ResolvedConnection, http: SupplierHttp, scope: str) -> _Token:
    response = await http.request(
        "POST",
        connection.base_url.rstrip("/") + TOKEN_PATH,
        headers={"Authorization": _basic(connection), "Accept": "application/json"},
        data={"grant_type": "client_credentials", "scope": scope},
        idempotent=True,
        authenticate=False,
    )
    # 401 invalid_client = wrong user name or password; 400 = malformed credentials or scope.
    if response.status_code in (400, 401):
        raise SupplierAuthError(
            "eBookingCenter rejected the user name or password.",
            supplier_status=response.status_code,
        )
    if response.status_code != 200:
        raise http_error(response, "eBookingCenter's token service failed.")
    try:
        body = response.json()
        value = str(body["access_token"])
        ttl = float(body.get("expires_in", 3600))
    except (ValueError, KeyError, TypeError) as exc:
        raise SupplierAuthError("The eBookingCenter token answer was not understood.") from exc
    lifetime = max(ttl - REFRESH_MARGIN_SECONDS, ttl / 2)
    return _Token(value, time.monotonic() + lifetime)


class TokenCache:
    def __init__(self) -> None:
        self._tokens: dict[str, _Token] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    @staticmethod
    def _key(connection: ResolvedConnection, scope: str) -> str:
        fingerprint = hashlib.sha256(
            "\x00".join(
                (
                    connection.secrets[USERNAME],
                    connection.secrets[PASSWORD],
                    scope,
                    connection.base_url,
                )
            ).encode()
        ).hexdigest()
        return f"{connection.profile_id}:{fingerprint}"

    async def token(
        self,
        connection: ResolvedConnection,
        http: SupplierHttp,
        scope: str,
        *,
        rejected: str | None = None,
        fresh: bool = False,
    ) -> str:
        """The cached token, or a new one when there is none, it is about to expire, it
        is the one the supplier just `rejected`, or a `fresh` one is asked for."""
        key = self._key(connection, scope)
        async with self._locks.setdefault(key, asyncio.Lock()):
            cached = self._tokens.get(key)
            if (
                fresh
                or cached is None
                or cached.value == rejected
                or cached.expires_at <= time.monotonic()
            ):
                cached = await _fetch(connection, http, scope)
                self._tokens[key] = cached
            return cached.value

    def clear(self) -> None:
        self._tokens.clear()
        self._locks.clear()


TOKENS = TokenCache()
