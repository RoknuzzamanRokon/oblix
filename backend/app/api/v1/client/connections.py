"""Client-facing connection APIs.

- GET  /api/v1/client/connections               list this client's connections
- GET  /api/v1/client/connections/{supplier}    the connection OBLIX would use
- POST /api/v1/connections/{supplier}/{operation}   run a supplier operation
"""

from __future__ import annotations

import logging
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Header, Request
from fastapi.concurrency import run_in_threadpool

from app.api.deps import CurrentClient, DbSession, require_scope
from app.connection_manager.executor import execute
from app.connection_manager.resolver import ConnectionResolver
from app.core.context import get_request_id
from app.core.errors import ErrorCode, OblixError
from app.core.idempotency import IdempotencyStore, body_fingerprint
from app.core.operations import IDEMPOTENT_OPERATIONS, SupplierOperation
from app.db.enums import ClientScope
from app.schemas.client_api import ConnectionInfo, ConnectionList, OperationMeta, OperationResponse
from app.services.client_auth_service import ClientContext
from app.services.client_connection_service import ClientConnectionService

logger = logging.getLogger("oblix.client_api")

meta_router = APIRouter(prefix="/client/connections", tags=["client"])
operations_router = APIRouter(prefix="/connections", tags=["client-operations"])

ConnectionsReader = Annotated[ClientContext, Depends(require_scope(ClientScope.CONNECTIONS_READ))]

MAX_BODY_BYTES = 1_000_000


@meta_router.get("", response_model=ConnectionList)
def list_connections(ctx: ConnectionsReader, db: DbSession) -> ConnectionList:
    return ClientConnectionService(db).list(ctx)


@meta_router.get("/{supplier}", response_model=ConnectionInfo)
def get_connection(supplier: str, ctx: ConnectionsReader, db: DbSession) -> ConnectionInfo:
    return ClientConnectionService(db).get(ctx, supplier)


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
            return response

    try:
        resolution = await run_in_threadpool(
            ConnectionResolver(db).resolve_for_client, ctx, supplier, operation
        )
        outcome = await execute(resolution, operation, payload)
    except OblixError as exc:
        if idem_key:
            _store(request).abandon(idem_key)
        logger.info(
            "client operation failed",
            extra={
                "client_id": ctx.client_id,
                "supplier": supplier.lower(),
                "operation": operation.value,
                "code": exc.code,
            },
        )
        raise
    except Exception:
        if idem_key:
            _store(request).abandon(idem_key)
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
