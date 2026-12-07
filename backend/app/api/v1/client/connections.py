"""Client-facing connection APIs.

- GET  /api/v1/client/connections               list this client's connections
- GET  /api/v1/client/connections/{supplier}    the connection OBLIX would use
- POST /api/v1/connections/{supplier}/{operation}   run a supplier operation
"""

from __future__ import annotations

import logging
import time
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Header, Request
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.api.deps import CurrentClient, DbSession, require_scope
from app.connection_manager.executor import execute
from app.connection_manager.resolver import ConnectionResolver, Resolution
from app.core.context import get_request_id
from app.core.errors import ErrorCode, OblixError
from app.core.idempotency import IdempotencyStore, body_fingerprint
from app.core.operations import IDEMPOTENT_OPERATIONS, SupplierOperation
from app.db.enums import ClientScope
from app.schemas.client_api import ConnectionInfo, ConnectionList, OperationMeta, OperationResponse
from app.services.client_auth_service import ClientContext
from app.services.client_connection_service import ClientConnectionService
from app.services.request_log_service import record

logger = logging.getLogger("oblix.client_api")

meta_router = APIRouter(prefix="/client/connections", tags=["client"])
operations_router = APIRouter(prefix="/connections", tags=["client-operations"])

ConnectionsReader = Annotated[ClientContext, Depends(require_scope(ClientScope.CONNECTIONS_READ))]

MAX_BODY_BYTES = 1_000_000


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


@meta_router.get("", response_model=ConnectionList)
def list_connections(request: Request, ctx: ConnectionsReader, db: DbSession) -> ConnectionList:
    started = time.perf_counter()
    try:
        result = ClientConnectionService(db).list(ctx)
    except OblixError as exc:
        record(
            db,
            ctx,
            method="GET",
            endpoint=request.url.path,
            operation="list_connections",
            http_status=exc.status_code,
            latency_ms=_ms(started),
            error_code=exc.code,
            request_id=get_request_id(),
        )
        raise
    record(
        db,
        ctx,
        method="GET",
        endpoint=request.url.path,
        operation="list_connections",
        http_status=200,
        latency_ms=_ms(started),
        request_id=get_request_id(),
    )
    return result


@meta_router.get("/{supplier}", response_model=ConnectionInfo)
def get_connection(
    supplier: str, request: Request, ctx: ConnectionsReader, db: DbSession
) -> ConnectionInfo:
    started = time.perf_counter()
    try:
        result = ClientConnectionService(db).get(ctx, supplier)
    except OblixError as exc:
        record(
            db,
            ctx,
            method="GET",
            endpoint=request.url.path,
            operation="get_connection",
            supplier_slug=supplier.lower()[:100],
            http_status=exc.status_code,
            latency_ms=_ms(started),
            error_code=exc.code,
            request_id=get_request_id(),
        )
        raise
    record(
        db,
        ctx,
        method="GET",
        endpoint=request.url.path,
        operation="get_connection",
        supplier_slug=result.supplier,
        http_status=200,
        latency_ms=_ms(started),
        request_id=get_request_id(),
    )
    return result


def _logged_slug(resolution: Resolution | None, typed: str) -> str:
    """The supplier's slug as OBLIX spells it (eLonghotel) once it was found, else as typed
    (lower case), so Live traffic shows one supplier under one name."""
    return resolution.connection.supplier_slug if resolution is not None else typed


def _resolve(
    db: Session, ctx: ClientContext, supplier: str, operation: SupplierOperation
) -> Resolution:
    """Finds the caller's connection, then gives the database connection back to the pool.

    The supplier call that follows can take as long as the connection timeout (90 s). A
    request that kept its pooled connection through it let a few slow suppliers use up the
    whole pool, and every other request then failed with INTERNAL_ERROR after waiting 30 s
    for one. Nothing is written here, and after this only values already loaded are read.
    The request log opens a new transaction when it writes.
    """
    try:
        return ConnectionResolver(db).resolve_for_client(ctx, supplier, operation)
    finally:
        db.close()


def _store(request: Request) -> IdempotencyStore:
    store = getattr(request.app.state, "idempotency_store", None)
    if store is None:
        store = IdempotencyStore()
        request.app.state.idempotency_store = store
    return store


@operations_router.post("/{supplier}/{operation}", response_model=OperationResponse)
async def run_operation(
    supplier: str,
    operation: SupplierOperation,
    request: Request,
    ctx: CurrentClient,
    db: DbSession,
    payload: Annotated[dict[str, Any], Body(default_factory=dict)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=200)] = None,
) -> OperationResponse:
    """Runs `operation` against the caller's own connection for `supplier`.

    The client is identified only by the bearer token; any client identifiers inside the
    payload are passed to the supplier untouched and never used to pick credentials.
    """
    started = time.perf_counter()
    endpoint = request.url.path
    slug = supplier.lower()[:100]
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
        raise OblixError(ErrorCode.VALIDATION_ERROR, "Request body is too large.", status_code=413)

    idem_key: str | None = None
    if idempotency_key and operation not in IDEMPOTENT_OPERATIONS:
        idem_key = (
            f"{ctx.client_id}:{ctx.environment}:{supplier.lower()}:{operation}:{idempotency_key}"
        )
        replay = _store(request).begin(idem_key, body_fingerprint(payload))
        if replay is not None:
            response = OperationResponse.model_validate(replay)
            response.meta.idempotent_replay = True
            await run_in_threadpool(
                record,
                db,
                ctx,
                method="POST",
                endpoint=endpoint,
                operation=operation.value,
                supplier_slug=slug,
                http_status=200,
                latency_ms=_ms(started),
                request_id=get_request_id(),
            )
            return response

    resolution: Resolution | None = None
    try:
        resolution = await run_in_threadpool(_resolve, db, ctx, supplier, operation)
        outcome = await execute(resolution, operation, payload)
    except OblixError as exc:
        if idem_key:
            _store(request).abandon(idem_key)
        details = exc.details if isinstance(exc.details, dict) else {}
        await run_in_threadpool(
            record,
            db,
            ctx,
            method="POST",
            endpoint=endpoint,
            operation=operation.value,
            supplier_slug=_logged_slug(resolution, slug),
            http_status=exc.status_code,
            latency_ms=_ms(started),
            error_code=exc.code,
            supplier_status=details.get("supplier_status"),
            request_id=get_request_id(),
        )
        logger.info(
            "client operation failed",
            extra={
                "client_id": ctx.client_id,
                "supplier": _logged_slug(resolution, slug),
                "operation": operation.value,
                "code": exc.code,
                "supplier_status": details.get("supplier_status"),
                "supplier_code": details.get("supplier_code"),
                "retryable": details.get("retryable"),
            },
        )
        raise
    except Exception:
        if idem_key:
            _store(request).abandon(idem_key)
        await run_in_threadpool(
            record,
            db,
            ctx,
            method="POST",
            endpoint=endpoint,
            operation=operation.value,
            supplier_slug=_logged_slug(resolution, slug),
            http_status=500,
            latency_ms=_ms(started),
            error_code=ErrorCode.INTERNAL_ERROR,
            request_id=get_request_id(),
        )
        raise

    response = OperationResponse(
        supplier=resolution.connection.supplier_slug,
        operation=operation.value,
        environment=resolution.connection.environment,
        profile_code=resolution.connection.profile_code,
        data=outcome.result.data,
        meta=OperationMeta(
            request_id=get_request_id(),
            latency_ms=outcome.latency_ms,
            attempts=outcome.attempts,
            supplier_status=outcome.result.supplier_status,
        ),
    )
    if idem_key:
        _store(request).complete(idem_key, response.model_dump(mode="json"))
    await run_in_threadpool(
        record,
        db,
        ctx,
        method="POST",
        endpoint=endpoint,
        operation=operation.value,
        supplier_slug=resolution.connection.supplier_slug,
        profile_id=resolution.connection.profile_id,
        http_status=200,
        latency_ms=_ms(started),
        supplier_status=outcome.result.supplier_status,
        attempts=outcome.attempts,
        request_id=get_request_id(),
    )
    logger.info(
        "client operation",
        extra={
            "client_id": ctx.client_id,
            "supplier": resolution.connection.supplier_slug,
            "operation": operation.value,
            "profile_id": resolution.connection.profile_id,
            "latency_ms": outcome.latency_ms,
            "supplier_status": outcome.result.supplier_status,
        },
    )
    return response
