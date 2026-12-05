"""Records client API calls for the live traffic view and summarises them, per client or overall.

Only call facts are stored (endpoint, status, latency, error code). Request and response
bodies, headers, tokens and credentials are never written.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import ErrorCode
from app.db.base import utcnow
from app.db.models.client import Client
from app.db.models.request_log import ClientRequestLog
from app.db.models.token import ClientApiToken
from app.schemas.traffic import (
    TrafficApp,
    TrafficCell,
    TrafficClient,
    TrafficEndpoint,
    TrafficEvent,
    TrafficProblem,
    TrafficResponse,
    TrafficSummary,
    TrafficSupplier,
)
from app.services.client_auth_service import ClientContext

logger = logging.getLogger("oblix.request_log")

MAX_WINDOW_ROWS = 20000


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


def _blocked(status: str, supplier_status: int | None, error_code: str | None) -> bool:
    return status == "failed" and supplier_status is None and error_code not in _REACHED_SUPPLIER


def blocked_at_oblix(row: ClientRequestLog) -> bool:
    """True when OBLIX refused the call itself, so the supplier was never contacted."""
    return _blocked(row.status, row.supplier_status, row.error_code)


def _event(row: ClientRequestLog, tokens: dict[int, ClientApiToken]) -> TrafficEvent:
    token = tokens.get(row.token_id) if row.token_id is not None else None
    return TrafficEvent(
        id=row.id,
        client_id=row.client_id,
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


@dataclass
class _Acc:
    """Running totals for one group of calls in the window."""

    count: int = 0
    failed: int = 0
    last_minute: int = 0
    latencies: list[int] = field(default_factory=list)

    def add(self, latency_ms: int, failed: bool, recent: bool) -> None:
        self.count += 1
        self.failed += failed
        self.last_minute += recent
        self.latencies.append(latency_ms)

    @property
    def p95(self) -> int | None:
        return _percentile(self.latencies, 0.95)


# Only the columns the window aggregates need: much lighter than full rows.
_WINDOW_COLUMNS = (
    ClientRequestLog.client_id,
    ClientRequestLog.token_id,
    ClientRequestLog.environment,
    ClientRequestLog.method,
    ClientRequestLog.endpoint,
    ClientRequestLog.supplier_slug,
    ClientRequestLog.operation,
    ClientRequestLog.status,
    ClientRequestLog.http_status,
    ClientRequestLog.error_code,
    ClientRequestLog.supplier_status,
    ClientRequestLog.latency_ms,
    ClientRequestLog.created_at,
)


def traffic(
    db: Session,
    client_id: int | None,
    *,
    window_minutes: int,
    after_id: int | None,
    limit: int,
    environment: str | None = None,
) -> TrafficResponse:
    """Newest calls plus window aggregates, for one client or (client_id=None) all clients."""
    now = utcnow()
    since = now - timedelta(minutes=window_minutes)

    scope = []
    if client_id is not None:
        scope.append(ClientRequestLog.client_id == client_id)
    if environment:
        scope.append(ClientRequestLog.environment == environment)

    events_stmt = select(ClientRequestLog).where(*scope)
    if after_id is not None:
        events_stmt = events_stmt.where(ClientRequestLog.id > after_id)
    events = db.scalars(events_stmt.order_by(ClientRequestLog.id.desc()).limit(limit)).all()

    window = db.execute(
        select(*_WINDOW_COLUMNS)
        .where(*scope, ClientRequestLog.created_at >= since)
        .order_by(ClientRequestLog.id.desc())
        .limit(MAX_WINDOW_ROWS)
    ).all()

    token_ids = {r.token_id for r in window if r.token_id is not None}
    token_ids |= {e.token_id for e in events if e.token_id is not None}
    tokens: dict[int, ClientApiToken] = {}
    if token_ids:
        tokens = {
            t.id: t
            for t in db.scalars(select(ClientApiToken).where(ClientApiToken.id.in_(token_ids)))
        }
    client_ids = {r.client_id for r in window}
    names: dict[int, tuple[str, str]] = {}
    if client_ids:
        names = {
            c.id: (c.client_code, c.client_name)
            for c in db.execute(
                select(Client.id, Client.client_code, Client.client_name).where(
                    Client.id.in_(client_ids)
                )
            )
        }

    buckets = [0] * window_minutes
    failed_buckets = [0] * window_minutes
    total = _Acc()
    blocked = 0
    clients: dict[int, tuple[_Acc, list[int], datetime]] = {}
    endpoints: dict[tuple[str, str], tuple[_Acc, TrafficEndpoint]] = {}
    suppliers: dict[str, _Acc] = {}
    cells: dict[tuple[int, str], _Acc] = {}
    apps: dict[tuple[int, int | None], TrafficApp] = {}
    problems: dict[tuple[int, str, str, str | None], TrafficProblem] = {}

    for row in window:  # newest first
        failed = row.status == "failed"
        age_s = (now - row.created_at).total_seconds()
        recent = age_s < 60
        slot = window_minutes - 1 - min(max(int(age_s // 60), 0), window_minutes - 1)
        buckets[slot] += 1
        failed_buckets[slot] += failed
        total.add(row.latency_ms, failed, recent)
        is_blocked = _blocked(row.status, row.supplier_status, row.error_code)
        blocked += is_blocked

        entry = clients.get(row.client_id)
        if entry is None:
            entry = clients[row.client_id] = (_Acc(), [0] * window_minutes, row.created_at)
        entry[0].add(row.latency_ms, failed, recent)
        entry[1][slot] += 1

        app = apps.get((row.client_id, row.token_id))
        if app is None:
            token = tokens.get(row.token_id) if row.token_id is not None else None
            app = apps[(row.client_id, row.token_id)] = TrafficApp(
                client_id=row.client_id,
                token_id=row.token_id,
                token_name=token.token_name if token else "Deleted token",
                token_prefix=token.display_prefix if token else None,
                environment=row.environment,
                count=0,
                failed=0,
                last_at=row.created_at,
            )
        app.count += 1
        app.failed += failed

        ep_key = (row.method, row.endpoint)
        ep_entry = endpoints.get(ep_key)
        if ep_entry is None:
            ep_entry = endpoints[ep_key] = (
                _Acc(),
                TrafficEndpoint(
                    method=row.method,
                    endpoint=row.endpoint,
                    supplier_slug=row.supplier_slug,
                    operation=row.operation,
                    count=0,
                    failed=0,
                    last_minute=0,
                    avg_ms=0,
                    p50_ms=None,
                    p95_ms=None,
                    last_status=row.status,
                    last_http_status=row.http_status,
                    last_error_code=row.error_code,
                    last_at=row.created_at,
                ),
            )
        ep_entry[0].add(row.latency_ms, failed, recent)

        if row.supplier_slug:
            suppliers.setdefault(row.supplier_slug, _Acc()).add(row.latency_ms, failed, recent)
            cells.setdefault((row.client_id, row.supplier_slug), _Acc()).add(
                row.latency_ms, failed, recent
            )

        if failed:
            pkey = (row.client_id, row.error_code or "UNKNOWN", row.operation, row.supplier_slug)
            problem = problems.get(pkey)
            if problem is None:
                problem = problems[pkey] = TrafficProblem(
                    client_id=row.client_id,
                    error_code=pkey[1],
                    operation=row.operation,
                    supplier_slug=row.supplier_slug,
                    blocked_at_oblix=is_blocked,
                    count=0,
                    last_at=row.created_at,
                )
            problem.count += 1

    endpoint_rows = []
    for acc, ep in endpoints.values():
        ep.count, ep.failed, ep.last_minute = acc.count, acc.failed, acc.last_minute
        ep.avg_ms = round(sum(acc.latencies) / acc.count) if acc.count else 0
        ep.p50_ms = _percentile(acc.latencies, 0.5)
        ep.p95_ms = acc.p95
        endpoint_rows.append(ep)

    client_rows = [
        TrafficClient(
            client_id=cid,
            client_code=names.get(cid, (f"#{cid}", ""))[0],
            client_name=names.get(cid, ("", ""))[1],
            count=acc.count,
            failed=acc.failed,
            last_minute=acc.last_minute,
            p95_ms=acc.p95,
            last_at=last_at,
            per_minute=per_minute,
        )
        for cid, (acc, per_minute, last_at) in clients.items()
    ]
    supplier_rows = [
        TrafficSupplier(
            supplier_slug=slug,
            count=acc.count,
            failed=acc.failed,
            last_minute=acc.last_minute,
            p95_ms=acc.p95,
        )
        for slug, acc in suppliers.items()
    ]
    cell_rows = [
        TrafficCell(
            client_id=cid, supplier_slug=slug, count=acc.count, failed=acc.failed, p95_ms=acc.p95
        )
        for (cid, slug), acc in sorted(cells.items())
    ]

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
            total=total.count,
            failed=total.failed,
            blocked=blocked,
            success_rate=(
                round((total.count - total.failed) / total.count, 4) if total.count else None
            ),
            p50_ms=_percentile(total.latencies, 0.5),
            p95_ms=total.p95,
            per_minute=buckets,
            failed_per_minute=failed_buckets,
            truncated=len(window) >= MAX_WINDOW_ROWS,
        ),
        clients=sorted(client_rows, key=lambda c: (-c.count, c.client_code)),
        endpoints=sorted(endpoint_rows, key=lambda e: (-e.count, e.endpoint)),
        suppliers=sorted(supplier_rows, key=lambda s: (-s.count, s.supplier_slug)),
        cells=cell_rows,
        apps=sorted(apps.values(), key=lambda a: (-a.count, a.token_name)),
        problems=sorted(problems.values(), key=lambda p: (-p.count, -p.last_at.timestamp())),
    )


def prune(db: Session, *, older_than_days: int) -> int:
    """Deletes request log rows older than the given age. Returns the number removed."""
    cutoff = utcnow() - timedelta(days=older_than_days)
    result = db.execute(delete(ClientRequestLog).where(ClientRequestLog.created_at < cutoff))
    db.commit()
    return int(getattr(result, "rowcount", 0) or 0)
