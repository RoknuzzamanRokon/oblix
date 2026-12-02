"""Runs a supplier operation for a resolved connection and sanitises failures."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.connection_manager.error_scrub import scrub_error
from app.connection_manager.http_client import SupplierHttpClient
from app.connection_manager.resolver import Resolution
from app.core.errors import OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.auth import strategy_for
from app.supplier_adapters.base.exceptions import SupplierApiError

logger = logging.getLogger("oblix.executor")


@dataclass
class ExecutionResult:
    result: AdapterResult
    latency_ms: int
    attempts: int


async def execute(
    resolution: Resolution,
    operation: SupplierOperation,
    payload: dict[str, Any],
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> ExecutionResult:
    connection = resolution.connection
    started = time.perf_counter()
    async with SupplierHttpClient(
        connection,
        strategy_for(connection.auth_type),
        transport=transport,
        ipv4_only=resolution.adapter.contract.ipv4_only,
    ) as http:
        try:
            result = await resolution.adapter.execute(operation, connection, payload, http)
        except OblixError as exc:
            scrub_error(exc, connection.secrets)
            raise
        except Exception as exc:  # adapter bug or unexpected supplier data
            logger.error(
                "adapter failure",
                extra={
                    "supplier": connection.supplier_slug,
                    "operation": operation.value,
                    "error": type(exc).__name__,
                },
            )
            raise SupplierApiError(
                "The supplier response could not be processed.", retryable=False
            ) from exc
        attempts = http.attempts
    return ExecutionResult(
        result=result,
        latency_ms=int((time.perf_counter() - started) * 1000),
        attempts=attempts,
    )
