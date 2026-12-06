"""HTTP client used by adapters for one resolved connection.

Enforces, for every request:
- target host is one of the supplier's allowed hosts, https only (http for loopback in
  non-production), no redirects followed;
- resolved IP addresses are public (DNS rebinding / internal network protection);
- profile timeout; retries only for idempotent calls on network errors / 502-504 /
  Cloudflare's 520-524;
- answers up to supplier_max_response_bytes (decompressed), counted while they are read;
- authentication via the connection's auth strategy;
- logs with method, host, path, status and latency only (no headers, query or bodies).
"""

from __future__ import annotations

import asyncio
import logging
import socket
import time
from types import TracebackType
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.url_safety import LOOPBACK_HOSTS, host_matches, is_public_ip
from app.supplier_adapters.base.auth import AuthStrategy
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import (
    SupplierApiError,
    SupplierResponseTooLargeError,
    SupplierTimeoutError,
)

logger = logging.getLogger("oblix.supplier_http")

RETRYABLE_STATUS = frozenset({502, 503, 504, 520, 521, 522, 523, 524})  # 52x: Cloudflare
# The outgoing side of a connection, not a listening socket: any local IPv4 address.
IPV4_ANY = "0.0.0.0"  # noqa: S104
_BACKOFF_BASE = 0.2


class BlockedDestinationError(SupplierApiError):
    def __init__(self) -> None:
        super().__init__(
            "The supplier destination is not allowed by OBLIX policy.", retryable=False
        )


async def _resolve_ips(host: str, port: int, family: int = socket.AF_UNSPEC) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, family=family, type=socket.SOCK_STREAM)
    return sorted({str(info[4][0]) for info in infos})


class SupplierHttpClient:
    def __init__(
        self,
        connection: ResolvedConnection,
        auth: AuthStrategy | None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        ipv4_only: bool = False,
    ) -> None:
        self.connection = connection
        self.auth = auth
        self.settings = get_settings()
        # A local IPv4 address makes the transport resolve and connect over IPv4 only.
        self._family = socket.AF_INET if ipv4_only else socket.AF_UNSPEC
        if transport is None and ipv4_only:
            transport = httpx.AsyncHTTPTransport(local_address=IPV4_ANY)
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(connection.timeout_seconds),
            follow_redirects=False,
            transport=transport,
            headers={"User-Agent": "OBLIX/0.1"},
        )
        self.attempts = 0

    async def __aenter__(self) -> SupplierHttpClient:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self._client.aclose()

    # --- destination policy -----------------------------------------------------------
    async def _check_destination(self, url: httpx.URL) -> None:
        host = (url.host or "").lower()
        loopback = host in LOOPBACK_HOSTS
        allow_loopback = not self.settings.is_production
        if url.scheme != "https" and not (url.scheme == "http" and loopback and allow_loopback):
            raise BlockedDestinationError()
        if loopback and not allow_loopback:
            raise BlockedDestinationError()
        if not any(host_matches(host, allowed) for allowed in self.connection.allowed_hosts):
            raise BlockedDestinationError()
        if loopback or not self.settings.ssrf_dns_check:
            return
        try:
            port = url.port or (443 if url.scheme == "https" else 80)
            ips = await _resolve_ips(host, port, self._family)
        except OSError as exc:
            raise SupplierApiError(
                "The supplier host could not be resolved.", retryable=True
            ) from exc
        if not ips or not all(is_public_ip(ip) for ip in ips):
            raise BlockedDestinationError()

    # --- SupplierHttp protocol ----------------------------------------------------------
    async def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, Any] | None = None,
        json: Any = None,
        content: bytes | str | None = None,
        data: dict[str, Any] | None = None,
        idempotent: bool = False,
        authenticate: bool = True,
    ) -> httpx.Response:
        request = self._client.build_request(
            method.upper(),
            url,
            headers=headers,
            params=params,
            json=json,
            content=content,
            data=data,
        )
        await self._check_destination(request.url)
        if authenticate and self.auth is not None:
            await self.auth.apply(request, self.connection, self)

        max_attempts = 1 + (self.connection.retry_limit if idempotent else 0)
        for attempt in range(1, max_attempts + 1):
            self.attempts += 1
            started = time.perf_counter()
            try:
                response = await self._client.send(request, stream=True)
                retry = response.status_code in RETRYABLE_STATUS and attempt < max_attempts
                if retry:
                    await response.aclose()
                else:
                    await self._read_body(response)
            except SupplierResponseTooLargeError as exc:
                self._log(request, exc.supplier_status, started, attempt, "too_large")
                raise
            except httpx.TimeoutException as exc:
                self._log(request, None, started, attempt, "timeout")
                if attempt < max_attempts:
                    await asyncio.sleep(_BACKOFF_BASE * 2 ** (attempt - 1))
                    continue
                raise SupplierTimeoutError() from exc
            except httpx.TransportError as exc:
                self._log(request, None, started, attempt, type(exc).__name__)
                if attempt < max_attempts:
                    await asyncio.sleep(_BACKOFF_BASE * 2 ** (attempt - 1))
                    continue
                raise SupplierApiError(
                    "Could not connect to the supplier.", retryable=True
                ) from exc

            self._log(request, response.status_code, started, attempt, None)
            if retry:
                await asyncio.sleep(_BACKOFF_BASE * 2 ** (attempt - 1))
                continue
            return response
        raise SupplierApiError("The supplier request failed.", retryable=True)  # pragma: no cover

    async def _read_body(self, response: httpx.Response) -> None:
        """Read the body (decompressed), and stop as soon as it passes the size limit: an
        oversized answer is refused before it is all in memory, not after."""
        limit = self.settings.supplier_max_response_bytes
        chunks: list[bytes] = []
        size = 0
        try:
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > limit:
                    raise SupplierResponseTooLargeError(limit, supplier_status=response.status_code)
                chunks.append(chunk)
        finally:
            await response.aclose()
        # As httpx's own Response.aread() keeps it: .content, .text and .json() work as usual.
        response._content = b"".join(chunks)

    def _log(
        self,
        request: httpx.Request,
        status: int | None,
        started: float,
        attempt: int,
        error: str | None,
    ) -> None:
        logger.info(
            "supplier request",
            extra={
                "supplier": self.connection.supplier_slug,
                "profile_id": self.connection.profile_id,
                "client_id": self.connection.client_id,
                "method": request.method,
                "host": request.url.host,
                "path": request.url.path,
                "status": status,
                "attempt": attempt,
                "error": error,
                "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            },
        )
