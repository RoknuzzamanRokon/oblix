"""Travelrobot (Booking Agora API) tokens.

    POST {base}/v0/General.svc/Rest/Json/CreateTokenV2
    {"channelCredential": {"ChannelCode": "..", "ChannelPassword": ".."}}
    -> {"HasError": false, "Result": {"TokenCode": ".."}, ...}

The token travels inside every other request body (not in a header). It is valid 120
minutes; as cache-rate-supplier does, OBLIX keeps it in memory 90 minutes per connection
and credentials (a credential change means a new token), and gets a new one sooner when
a call answers GE0002 "Invalid token code". Tokens are never logged or returned to
clients.

Errors come as HTTP 200 with HasError true, ErrorCode and ErrorMessage. GE0001
"Unauthorised access" = wrong channel code or password. The API is behind Cloudflare,
which answers HTTP 403 "Unauthorised access!" to an IP address Travelrobot has not
whitelisted.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.supplier_adapters.base.adapter import check_response, parse_json_body
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp

# Credential keys stored per connection (dashboard > connection > Credentials).
CHANNEL_CODE = "channel_code"
CHANNEL_PASSWORD = "channel_password"

TOKEN_PATH = "/v0/General.svc/Rest/Json/CreateTokenV2"
TOKEN_SECONDS = 90 * 60  # valid 120 minutes: renewed after 90, as cache-rate-supplier
WRONG_CREDENTIALS = "GE0001"

HEADERS = {"Accept": "application/json", "Accept-Encoding": "gzip"}

IP_REFUSED = (
    "Travelrobot refused this server's IP address (HTTP 403): Travelrobot must whitelist "
    "the OBLIX server's IPv4 address."
)


def check_ip(response: httpx.Response) -> None:
    if response.status_code == 403:
        raise SupplierAuthError(IP_REFUSED, supplier_status=403)


def describe(data: Any) -> str:
    """The error of an answer as text: "GE0002: Invalid token code"."""
    if not isinstance(data, dict):
        return "no error details"
    message = data.get("ErrorMessage") or data.get("UserFriendlyErrorMessage")
    return f"{data.get('ErrorCode')}: {message}"


def error_code(data: Any) -> str | None:
    if isinstance(data, dict) and data.get("HasError"):
        return str(data.get("ErrorCode"))
    return None


@dataclass
class _Token:
    value: str
    expires_at: float


async def _create(connection: ResolvedConnection, http: SupplierHttp) -> _Token:
    response = await http.request(
        "POST",
        connection.base_url.rstrip("/") + TOKEN_PATH,
        headers=HEADERS,
        json={
            "channelCredential": {
                "ChannelCode": connection.secrets[CHANNEL_CODE].strip(),
                "ChannelPassword": connection.secrets[CHANNEL_PASSWORD],
            }
        },
        idempotent=True,
        authenticate=False,
    )
    check_ip(response)
    check_response(response)
    data = parse_json_body(response)
    code = error_code(data)
    if code == WRONG_CREDENTIALS:
        raise SupplierAuthError(
            "Travelrobot rejected the channel code or password.", supplier_code=code
        )
    if code is not None:
        raise SupplierApiError(
            f"Travelrobot token request failed: {describe(data)}", supplier_code=code
        )
    result = data.get("Result") if isinstance(data, dict) else None
    token = result.get("TokenCode") if isinstance(result, dict) else None
    if not token:
        raise SupplierApiError("Travelrobot token request failed: no token in the answer.")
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
                    connection.secrets[CHANNEL_CODE],
                    connection.secrets[CHANNEL_PASSWORD],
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
        is the one Travelrobot just `rejected`, or a `fresh` one is asked for."""
        key = self._key(connection)
        async with self._locks.setdefault(key, asyncio.Lock()):
            cached = self._tokens.get(key)
            if (
                fresh
                or cached is None
                or cached.value == rejected
                or cached.expires_at <= time.monotonic()
            ):
                cached = await _create(connection, http)
                self._tokens[key] = cached
            return cached.value

    def clear(self) -> None:
        self._tokens.clear()
        self._locks.clear()


TOKENS = TokenCache()
