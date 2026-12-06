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
"Unauthorised access" = wrong channel code or password, but Travelrobot also answers it
now and then for credentials that work (2026-12-05: 18 GE0001 among 4,586 searches of
one connection, every one between successful searches). So GE0001 for credentials that
got a token less than 120 minutes ago (the token's lifetime) is a temporary refusal the
client may ask again for; otherwise it is an authentication failure. The API is behind
Cloudflare, which answers HTTP 403 "Unauthorised access!" to an IP address Travelrobot
has not whitelisted.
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
TOKEN_LIFETIME = 120 * 60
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
    issued_at: float
    expires_at: float


def _refused(code: str, accepted_at: float | None) -> Exception:
    """GE0001: an authentication failure, unless Travelrobot issued a token for the same
    credentials less than TOKEN_LIFETIME ago; then a temporary refusal (retryable)."""
    elapsed = None if accepted_at is None else time.monotonic() - accepted_at
    if elapsed is not None and elapsed < TOKEN_LIFETIME:
        return SupplierApiError(
            "Travelrobot refused a new token (GE0001 Unauthorised access) for the channel "
            f"code and password it accepted {int(elapsed // 60)} minutes ago: a temporary "
            "Travelrobot problem, ask again.",
            supplier_code=code,
            retryable=True,
        )
    return SupplierAuthError(
        "Travelrobot rejected the channel code or password.", supplier_code=code
    )


async def _create(
    connection: ResolvedConnection, http: SupplierHttp, accepted_at: float | None = None
) -> _Token:
    """A new token. `accepted_at`: when Travelrobot last issued one for these credentials."""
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
        raise _refused(code, accepted_at)
    if code is not None:
        raise SupplierApiError(
            f"Travelrobot token request failed: {describe(data)}", supplier_code=code
        )
    result = data.get("Result") if isinstance(data, dict) else None
    token = result.get("TokenCode") if isinstance(result, dict) else None
    if not token:
        raise SupplierApiError("Travelrobot token request failed: no token in the answer.")
    now = time.monotonic()
    return _Token(str(token), now, now + TOKEN_SECONDS)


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
                # A failed request keeps the old entry: its issued_at still says when
                # these credentials last worked.
                cached = await _create(
                    connection, http, cached.issued_at if cached is not None else None
                )
                self._tokens[key] = cached
            return cached.value

    def clear(self) -> None:
        self._tokens.clear()
        self._locks.clear()


TOKENS = TokenCache()
