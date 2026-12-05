"""Records client API calls for the live traffic view and summarises them.

Only call facts are stored (endpoint, status, latency, error code). Request and response
bodies, headers, tokens and credentials are never written.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.db.base import utcnow
from app.db.models.request_log import ClientRequestLog
from app.db.models.token import ClientApiToken
from app.schemas.traffic import (
    TrafficApp,
    TrafficEndpoint,
    TrafficEvent,
    TrafficProblem,
    TrafficResponse,
    TrafficSummary,
)
from app.services.client_auth_service import ClientContext

logger = logging.getLogger("oblix.request_log")

MAX_WINDOW_ROWS = 5000


def record(
    db: Session,
    ctx: ClientContext,
    *,
    method: str,
    endpoint: str,
    operation: str,
    http_status: int,
    latency_ms: int,
    supplier_slug: str | None = None,
    profile_id: int | None = None,
    error_code: str | None = None,
    supplier_status: int | None = None,
    attempts: int = 0,
    request_id: str | None = None,
) -> None:
    """Best effort: a logging failure must never change the client's response."""
    client_id, token_id, environment = ctx.client_id, ctx.token.id, ctx.environment
    try:
        db.rollback()  # drop anything a failed request left pending
        db.add(
            ClientRequestLog(
                client_id=client_id,
                token_id=token_id,
                profile_id=profile_id,
                environment=environment,
                method=method,
                endpoint=endpoint[:200],
                supplier_slug=supplier_slug,
                operation=operation,
                status="success" if http_status < 400 else "failed",
                http_status=http_status,
                error_code=error_code,
                supplier_status=supplier_status,
                latency_ms=max(0, latency_ms),
                attempts=attempts,
                request_id=request_id,
                created_at=utcnow(),
            )
        )
        db.commit()
    except Exception as exc:  # pragma: no cover - defensive
        db.rollback()
        logger.warning("request log write failed", extra={"error": type(exc).__name__})


def _percentile(values: list[int], pct: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(pct * (len(ordered) - 1))))
    return ordered[index]


# Failures that happen at or after the supplier call. Anything else is OBLIX refusing first.
_REACHED_SUPPLIER = {
    ErrorCode.SUPPLIER_AUTH_FAILED,
    ErrorCode.SUPPLIER_TIMEOUT,
    ErrorCode.SUPPLIER_API_ERROR,
    ErrorCode.SUPPLIER_RESPONSE_TOO_LARGE,
    ErrorCode.INTERNAL_ERROR,
}


def blocked_at_oblix(row: ClientRequestLog) -> bool:
    """True when OBLIX refused the call itself, so the supplier was never contacted."""
    return (
        row.status == "failed"
        and row.supplier_status is None
        and row.error_code not in _REACHED_SUPPLIER
    )


def _event(row: ClientRequestLog, tokens: dict[int, ClientApiToken]) -> TrafficEvent:
    token = tokens.get(row.token_id) if row.token_id is not None else None
    return TrafficEvent(
        id=row.id,
        created_at=row.created_at,
        method=row.method,
        endpoint=row.endpoint,
        environment=row.environment,
        supplier_slug=row.supplier_slug,
        operation=row.operation,
        profile_id=row.profile_id,
        token_id=row.token_id,
        status=row.status,
        http_status=row.http_status,
        error_code=row.error_code,
        supplier_status=row.supplier_status,
        latency_ms=row.latency_ms,
        attempts=row.attempts,
        request_id=row.request_id,
        token_name=token.token_name if token else None,
        token_prefix=token.display_prefix if token else None,
        blocked_at_oblix=blocked_at_oblix(row),
    )


def traffic(
    db: Session,
    client_id: int,
    *,
    window_minutes: int,
    after_id: int | None,
    limit: int,
    environment: str | None = None,
) -> TrafficResponse:
    now = utcnow()
    since = now - timedelta(minutes=window_minutes)
    tokens = {
        t.id: t
        for t in db.scalars(select(ClientApiToken).where(ClientApiToken.client_id == client_id))
    }

    scope = [ClientRequestLog.client_id == client_id]
    if environment:
        scope.append(ClientRequestLog.environment == environment)

    events_stmt = select(ClientRequestLog).where(*scope)
    if after_id is not None:
        events_stmt = events_stmt.where(ClientRequestLog.id > after_id)
    events = db.scalars(events_stmt.order_by(ClientRequestLog.id.desc()).limit(limit)).all()

    window = db.scalars(
        select(ClientRequestLog)
        .where(*scope, ClientRequestLog.created_at >= since)
        .order_by(ClientRequestLog.id.desc())
        .limit(MAX_WINDOW_ROWS)
    ).all()

    buckets = [0] * window_minutes
    failed_buckets = [0] * window_minutes
    endpoints: dict[tuple[str, str, str], TrafficEndpoint] = {}
    latencies: dict[tuple[str, str, str], list[int]] = {}
    apps: dict[int | None, TrafficApp] = {}
    problems: dict[tuple[str, str, str | None], TrafficProblem] = {}
    for row in window:  # newest first
        app = apps.get(row.token_id)
        if app is None:
            token = tokens.get(row.token_id) if row.token_id is not None else None
            app = apps[row.token_id] = TrafficApp(
                token_id=row.token_id,
                token_name=token.token_name if token else "Deleted token",
                token_prefix=token.display_prefix if token else None,
                environment=row.environment,
                count=0,
                failed=0,
                last_at=row.created_at,
            )
        app.count += 1
        app.failed += row.status == "failed"
        if row.status == "failed":
            pkey = (row.error_code or "UNKNOWN", row.operation, row.supplier_slug)
            problem = problems.get(pkey)
            if problem is None:
                problem = problems[pkey] = TrafficProblem(
                    error_code=pkey[0],
                    operation=row.operation,
                    supplier_slug=row.supplier_slug,
                    blocked_at_oblix=blocked_at_oblix(row),
                    count=0,
                    last_at=row.created_at,
                )
            problem.count += 1
        age = int((now - row.created_at).total_seconds() // 60)
        slot = window_minutes - 1 - min(max(age, 0), window_minutes - 1)
        buckets[slot] += 1
        if row.status == "failed":
            failed_buckets[slot] += 1
        key = (row.method, row.endpoint, row.environment)
        ep = endpoints.get(key)
        if ep is None:
            ep = endpoints[key] = TrafficEndpoint(
                method=row.method,
                endpoint=row.endpoint,
                environment=row.environment,
                supplier_slug=row.supplier_slug,
                operation=row.operation,
                count=0,
                failed=0,
                avg_ms=0,
                p95_ms=None,
                last_status=row.status,
                last_http_status=row.http_status,
                last_error_code=row.error_code,
                last_at=row.created_at,
            )
            latencies[key] = []
        ep.count += 1
        ep.failed += row.status == "failed"
        latencies[key].append(row.latency_ms)

    for key, ep in endpoints.items():
        values = latencies[key]
        ep.avg_ms = round(sum(values) / len(values)) if values else 0
        ep.p95_ms = _percentile(values, 0.95)

    all_latency = [r.latency_ms for r in window]
    failed = sum(1 for r in window if r.status == "failed")
    latest = db.scalar(
        select(ClientRequestLog.id).where(*scope).order_by(ClientRequestLog.id.desc()).limit(1)
    )
    return TrafficResponse(
        client_id=client_id,
        environment=environment,
        window_minutes=window_minutes,
        generated_at=now,
        latest_id=latest,
        events=[_event(r, tokens) for r in events],
        summary=TrafficSummary(
            total=len(window),
            failed=failed,
            success_rate=round((len(window) - failed) / len(window), 4) if window else None,
            p50_ms=_percentile(all_latency, 0.5),
            p95_ms=_percentile(all_latency, 0.95),
            per_minute=buckets,
            failed_per_minute=failed_buckets,
            truncated=len(window) >= MAX_WINDOW_ROWS,
        ),
        endpoints=sorted(endpoints.values(), key=lambda e: (-e.count, e.endpoint)),
        apps=sorted(apps.values(), key=lambda a: (-a.count, a.token_name)),
        problems=sorted(problems.values(), key=lambda p: p.last_at, reverse=True),
    )


def prune(db: Session, *, older_than_days: int) -> int:
    """Deletes request log rows older than the given age. Returns the number removed."""
    cutoff = utcnow() - timedelta(days=older_than_days)
    result = db.execute(delete(ClientRequestLog).where(ClientRequestLog.created_at < cutoff))
    db.commit()
    return int(getattr(result, "rowcount", 0) or 0)
