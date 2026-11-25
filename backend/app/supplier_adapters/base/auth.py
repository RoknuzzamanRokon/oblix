"""Supplier authentication strategies.

A strategy adds authentication to an outgoing request using only the secrets and
non-secret auth_config of the resolved connection.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import time
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import AuthType
from app.supplier_adapters.base.exceptions import SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp


class AuthStrategy(Protocol):
    async def apply(
        self, request: httpx.Request, connection: ResolvedConnection, http: SupplierHttp
    ) -> None: ...


class NoAuth:
    async def apply(
        self, request: httpx.Request, connection: ResolvedConnection, http: SupplierHttp
    ) -> None:
        return None


class BasicAuth:
    async def apply(
        self, request: httpx.Request, connection: ResolvedConnection, http: SupplierHttp
    ) -> None:
        raw = f"{connection.secrets['username']}:{connection.secrets['password']}"
        request.headers["Authorization"] = "Basic " + base64.b64encode(raw.encode()).decode()


class ApiKeyAuth:
    """auth_config: header_name (default "X-API-Key") or query_param."""

    async def apply(
        self, request: httpx.Request, connection: ResolvedConnection, http: SupplierHttp
    ) -> None:
        key = connection.secrets["api_key"]
        query_param = connection.auth_config.get("query_param")
        if query_param:
            request.url = request.url.copy_merge_params({str(query_param): key})
            return
        header = str(connection.auth_config.get("header_name") or "X-API-Key")
        prefix = connection.auth_config.get("value_prefix")
        request.headers[header] = f"{prefix} {key}" if prefix else key


class BearerAuth:
    async def apply(
        self, request: httpx.Request, connection: ResolvedConnection, http: SupplierHttp
    ) -> None:
        request.headers["Authorization"] = f"Bearer {connection.secrets['token']}"


@dataclass
class _CachedToken:
    value: str
    expires_at: float


class OAuth2ClientCredentials:
    """auth_config: token_endpoint (required), scope, audience.

    Access tokens are cached in memory per profile + credential fingerprint, so a
    credential change automatically forces a new token. Never persisted or logged.
    """

    REFRESH_MARGIN_SECONDS = 60

    def __init__(self) -> None:
        self._cache: dict[str, _CachedToken] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _cache_key(self, connection: ResolvedConnection) -> str:
        fingerprint = hashlib.sha256(
            f"{connection.secrets['client_id']}\x00{connection.secrets['client_secret']}".encode()
        ).hexdigest()
        return f"{connection.profile_id}:{fingerprint}"

    def invalidate(self, profile_id: int) -> None:
        for key in [k for k in self._cache if k.startswith(f"{profile_id}:")]:
            del self._cache[key]

    async def _fetch(self, connection: ResolvedConnection, http: SupplierHttp) -> _CachedToken:
        endpoint = connection.auth_config.get("token_endpoint")
        if not endpoint:
            raise SupplierAuthError("OAuth2 token endpoint is not configured.")
        form = {
            "grant_type": "client_credentials",
            "client_id": connection.secrets["client_id"],
            "client_secret": connection.secrets["client_secret"],
        }
        for optional in ("scope", "audience"):
            if connection.auth_config.get(optional):
                form[optional] = str(connection.auth_config[optional])
        response = await http.request(
            "POST", str(endpoint), data=form, idempotent=True, authenticate=False
        )
        if response.status_code >= 400:
            raise SupplierAuthError()
        try:
            body = response.json()
            token = str(body["access_token"])
            ttl = float(body.get("expires_in", 300))
        except (ValueError, KeyError, TypeError) as exc:
            raise SupplierAuthError("The supplier token response was not understood.") from exc
        return _CachedToken(token, time.monotonic() + max(ttl, 1.0))

    async def apply(
        self, request: httpx.Request, connection: ResolvedConnection, http: SupplierHttp
    ) -> None:
        key = self._cache_key(connection)
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            cached = self._cache.get(key)
            if (
                cached is None
                or cached.expires_at - self.REFRESH_MARGIN_SECONDS <= time.monotonic()
            ):
                cached = await self._fetch(connection, http)
                self._cache[key] = cached
        request.headers["Authorization"] = f"Bearer {cached.value}"


_oauth2 = OAuth2ClientCredentials()

STRATEGIES: dict[AuthType, AuthStrategy] = {
    AuthType.NONE: NoAuth(),
    AuthType.BASIC: BasicAuth(),
    AuthType.API_KEY: ApiKeyAuth(),
    AuthType.BEARER: BearerAuth(),
    AuthType.OAUTH2_CLIENT_CREDENTIALS: _oauth2,
}


def strategy_for(auth_type: str) -> AuthStrategy | None:
    """Returns None for CUSTOM: the adapter authenticates requests itself."""
    return STRATEGIES.get(AuthType(auth_type))


def invalidate_cached_tokens(profile_id: int) -> None:
    _oauth2.invalidate(profile_id)
