"""Dashboard summary counts (no secrets)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.db.models.client import Client
from app.db.models.connection_test import ConnectionTestLog
from app.db.models.profile import SupplierApiProfile
from app.db.models.supplier import Supplier
from app.db.models.token import ClientApiToken
from app.schemas.dashboard import CountBy, DashboardSummary, FailedTest


def _count_by(db: Session, column: object) -> CountBy:
    rows = db.execute(select(column, func.count()).group_by(column)).all()  # type: ignore[call-overload]
    by_status = {str(k): int(v) for k, v in rows}
    return CountBy(total=sum(by_status.values()), by_status=by_status)


def summary(db: Session) -> DashboardSummary:
    now = utcnow()
    active_token_filter = (
        ClientApiToken.revoked_at.is_(None),
        or_(ClientApiToken.expires_at.is_(None), ClientApiToken.expires_at > now),
    )
    active_tokens = db.scalar(select(func.count()).where(*active_token_filter)) or 0
    expiring = (
        db.scalar(
            select(func.count()).where(
                *active_token_filter,
                ClientApiToken.expires_at.is_not(None),
                ClientApiToken.expires_at <= now + timedelta(days=30),
            )
        )
        or 0
    )
    env_rows = db.execute(
        select(SupplierApiProfile.environment, func.count()).group_by(
            SupplierApiProfile.environment
        )
    ).all()
    failed = db.execute(
        select(ConnectionTestLog, SupplierApiProfile)
        .join(SupplierApiProfile, SupplierApiProfile.id == ConnectionTestLog.profile_id)
        .where(
            ConnectionTestLog.status == "failed",
            ConnectionTestLog.tested_at >= now - timedelta(hours=24),
        )
        .order_by(ConnectionTestLog.tested_at.desc())
        .limit(10)
    ).all()
    return DashboardSummary(
        clients=_count_by(db, Client.status),
        suppliers=_count_by(db, Supplier.status),
        connections=_count_by(db, SupplierApiProfile.status),
        connections_by_environment={str(k): int(v) for k, v in env_rows},
        active_tokens=int(active_tokens),
        tokens_expiring_30d=int(expiring),
        failed_tests_24h=[
            FailedTest(
                profile_id=profile.id,
                profile_code=profile.profile_code,
                client_code=profile.client.client_code,
                error_code=log.error_code,
                tested_at=log.tested_at,
            )
            for log, profile in failed
        ],
    )
