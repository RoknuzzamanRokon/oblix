"""Admin connection tests: resolve a specific profile and run the adapter's check."""

from __future__ import annotations

import logging
import time
from collections.abc import Sequence

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connection_manager.error_scrub import scrub_error
from app.connection_manager.http_client import SupplierHttpClient
from app.connection_manager.resolver import ConnectionResolver
from app.core.errors import OblixError
from app.core.redaction import redact_text
from app.db.models.connection_test import ConnectionTestLog
from app.db.models.profile import SupplierApiProfile
from app.services import audit_service
from app.services.audit_service import AuditAction
from app.services.auth_service import AdminContext
from app.supplier_adapters.base.auth import strategy_for
from app.supplier_adapters.base.connection import ResolvedConnection

logger = logging.getLogger("oblix.connection_test")


def _with_supplier_reason(exc: OblixError) -> str:
    """The error message, followed by the supplier's own code and words when it gave any."""
    details = exc.details if isinstance(exc.details, dict) else {}
    reason = " ".join(
        str(part)
        for part in (details.get("supplier_code"), details.get("supplier_message"))
        if part and str(part) not in exc.message
    )
    return f"{exc.message} Supplier: {reason}" if reason else exc.message


class ConnectionTestService:
    def __init__(self, db: Session) -> None:
        self.db = db

    async def run(self, profile: SupplierApiProfile, actor: AdminContext) -> ConnectionTestLog:
        started = time.perf_counter()
        status: str = "failed"
        code: str | None = None
        message: str | None = None
        connection: ResolvedConnection | None = None
        try:
            resolution = await run_in_threadpool(
                ConnectionResolver(self.db).resolve_profile, profile, None
            )
            connection = resolution.connection
            async with SupplierHttpClient(
                connection,
                strategy_for(connection.auth_type),
                ipv4_only=resolution.adapter.contract.ipv4_only,
            ) as http:
                message = await resolution.adapter.test_connection(connection, http)
            status = "success"
        except OblixError as exc:
            if connection is not None:
                scrub_error(exc, connection.secrets)
            code, message = exc.code.value, _with_supplier_reason(exc)
        except Exception as exc:  # never leak internals
            logger.error("connection test crashed", extra={"error": type(exc).__name__})
            code, message = "INTERNAL_ERROR", "The connection test failed unexpectedly."
        latency = int((time.perf_counter() - started) * 1000)

        entry = ConnectionTestLog(
            profile_id=profile.id,
            tested_by=actor.admin.id,
            status=status,
            latency_ms=latency,
            error_code=code,
            safe_message=redact_text(message or "")[:1000] or None,
        )
        self.db.add(entry)
        audit_service.record(
            self.db,
            AuditAction.CONNECTION_TESTED,
            actor=actor,
            client_id=profile.client_id,
            resource_type="profile",
            resource_id=profile.id,
            metadata={"status": status, "error_code": code, "latency_ms": latency},
        )
        self.db.commit()
        return entry

    def history(
        self, profile_id: int, *, offset: int, limit: int
    ) -> tuple[Sequence[ConnectionTestLog], int]:
        stmt = select(ConnectionTestLog).where(ConnectionTestLog.profile_id == profile_id)
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = self.db.scalars(
            stmt.order_by(ConnectionTestLog.tested_at.desc(), ConnectionTestLog.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
        return rows, int(total)
