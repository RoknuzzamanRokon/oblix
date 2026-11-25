"""Interface adapters use to talk HTTP. The concrete implementation (in the connection
manager) enforces allowed hosts, timeouts, retries and error sanitisation."""

from __future__ import annotations

from typing import Any, Protocol

import httpx


class SupplierHttp(Protocol):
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
    ) -> httpx.Response: ...
