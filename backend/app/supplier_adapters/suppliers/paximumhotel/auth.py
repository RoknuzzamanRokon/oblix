"""Paximum (SAN TSG TourVisio API) login tokens.

    POST {base}/v2/api/authenticationservice/login
    {"Agency": "..", "User": "..", "Password": ".."}
    -> {"header": {"success": true, ...}, "body": {"token": "..", "expiresOn": ".."}}

Every other call sends "Authorization: Bearer <token>". A token is valid 2 hours; as
cache-rate-supplier does, OBLIX keeps it in memory 90 minutes per connection and
credentials (a credential change means a new token), and gets a new one sooner when
Paximum answers TokenRequired. Tokens are never logged or returned to clients.

A refused login answers HTTP 200 with header.success false and the message code
InvalidUserInfo ("Incorrect username or password. Please check.").
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass
from typing import Any

from app.supplier_adapters.base.adapter import check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp

# Credential keys stored per connection (dashboard > connection > Credentials).
AGENCY = "agency"
USER = "user"
PASSWORD = "password"

LOGIN_PATH = "/v2/api/authenticationservice/login"
TOKEN_SECONDS = 90 * 60  # valid 2 hours: renewed after 90 minutes, as cache-rate-supplier
INVALID_LOGIN = "InvalidUserInfo"

HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}


def message_codes(data: Any) -> set[str]:
    return {str(m.get("code")) for m in messages(data)}


def messages(data: Any) -> list[dict[str, Any]]:
    header = data.get("header") if isinstance(data, dict) else None
    found = header.get("messages") if isinstance(header, dict) else None
    return [m for m in found if isinstance(m, dict)] if isinstance(found, list) else []


def describe(data: Any) -> str:
    """The messages of an answer as text: "Code: message; ..."."""
    return "; ".join(f"{m.get('code')}: {m.get('message')}" for m in messages(data))


@dataclass
class _Token:
    value: str
    expires_at: float


async def _login(connection: ResolvedConnection, http: SupplierHttp) -> _Token:
    response = await http.request(
        "POST",
        connection.base_url.rstrip("/") + LOGIN_PATH,
        headers=HEADERS,
        json={
            "Agency": connection.secrets[AGENCY].strip(),
            "User": connection.secrets[USER].strip(),
            "Password": connection.secrets[PASSWORD],
        },
        idempotent=True,
        authenticate=False,
    )
    if response.status_code in (401, 403):
        raise SupplierAuthError("Paximum rejected the agency, user or password.")
    check_response(response)
    data = parse_json_body(response)
    if INVALID_LOGIN in message_codes(data):
        raise SupplierAuthError("Paximum rejected the agency, user or password.")
    body = data.get("body") if isinstance(data, dict) else None
    token = body.get("token") if isinstance(body, dict) else None
    header = data.get("header") if isinstance(data, dict) else None
    if not token or not isinstance(header, dict) or not header.get("success"):
        reason = describe(data) or "no token in the answer"
        raise SupplierApiError(f"Paximum login failed: {reason}", supplier_status=200)
    return _Token(str(token), time.monotonic() + TOKEN_SECONDS)


class TokenCache:
    def __init__(self) -> None:
        self._tokens: dict[str, _Token] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    @staticmethod
    def _key(connection: ResolvedConnection) -> str:
        fingerprint = hashlib.sha256(
            "\x00".join(
                (
                    connection.secrets[AGENCY],
                    connection.secrets[USER],
                    connection.secrets[PASSWORD],
                    connection.base_url,
                )
            ).encode()
        ).hexdigest()
        return f"{connection.profile_id}:{fingerprint}"

    async def token(
        self,
        connection: ResolvedConnection,
        http: SupplierHttp,
        *,
        rejected: str | None = None,
        fresh: bool = False,
    ) -> str:
        """The cached token, or a new one when there is none, it is 90 minutes old, it
        is the one Paximum just `rejected`, or a `fresh` one is asked for."""
        key = self._key(connection)
        async with self._locks.setdefault(key, asyncio.Lock()):
            cached = self._tokens.get(key)
            if (
                fresh
                or cached is None
                or cached.value == rejected
                or cached.expires_at <= time.monotonic()
            ):
                cached = await _login(connection, http)
                self._tokens[key] = cached
            return cached.value

    def clear(self) -> None:
        self._tokens.clear()
        self._locks.clear()


TOKENS = TokenCache()
