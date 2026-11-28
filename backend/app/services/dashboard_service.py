"""Dashboard summary counts (no secrets)."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.encryption import EncryptionConfigError, get_keyring
from app.db.base import utcnow
from app.db.enums import ProfileStatus
from app.db.models.client import Client
from app.db.models.connection_test import ConnectionTestLog
from app.db.models.profile import SupplierApiProfile
from app.db.models.supplier import Supplier
from app.db.models.token import ClientApiToken
from app.schemas.dashboard import (
    AttentionItem,
    CountBy,
    DashboardDetail,
    DashboardSummary,
    FailedTest,
    HealthRow,
    SystemInfo,
)
from app.services.connection_config_service import ConnectionConfigService
from app.supplier_adapters.registry import get_contract

MAX_ATTENTION = 8
MAX_PROFILES_CHECKED = 500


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


def _latest_tests(db: Session, limit: int) -> list[tuple[ConnectionTestLog, SupplierApiProfile]]:
    latest = (
        select(ConnectionTestLog.profile_id, func.max(ConnectionTestLog.id).label("last_id"))
        .group_by(ConnectionTestLog.profile_id)
        .subquery()
    )
    rows = db.execute(
        select(ConnectionTestLog, SupplierApiProfile)
        .join(latest, latest.c.last_id == ConnectionTestLog.id)
        .join(SupplierApiProfile, SupplierApiProfile.id == ConnectionTestLog.profile_id)
        .order_by(ConnectionTestLog.tested_at.desc(), ConnectionTestLog.id.desc())
        .limit(limit)
    ).all()
    return [(log, profile) for log, profile in rows]


def _attention(db: Session) -> list[AttentionItem]:
    errors: list[AttentionItem] = []
    warnings: list[AttentionItem] = []

    # Connections that are switched on but cannot work as configured.
    config = ConnectionConfigService(db)
    profiles = db.scalars(
        select(SupplierApiProfile)
        .where(
            SupplierApiProfile.status.in_([ProfileStatus.ACTIVE.value, ProfileStatus.TESTING.value])
        )
        .order_by(SupplierApiProfile.environment.desc(), SupplierApiProfile.id)
        .limit(MAX_PROFILES_CHECKED)
    ).all()
    for profile in profiles:
        if not profile.client.is_active or not profile.supplier.is_active:
            continue
        if get_contract(profile.supplier.slug) is None:
            continue  # reported once per supplier below
        report = config.report(profile)
        if report.missing_credentials:
            missing = ", ".join(report.missing_credentials)
            warnings.append(
                AttentionItem(
                    severity="warn",
                    title=f"{profile.profile_code} is missing {missing}",
                    detail=f"This {profile.environment} connection cannot be used until it is set.",
                    resource_type="profile",
                    resource_id=profile.id,
                )
            )
        elif report.problems:
            warnings.append(
                AttentionItem(
                    severity="warn",
                    title=f"{profile.profile_code} is not ready",
                    detail=report.problems[0],
                    resource_type="profile",
                    resource_id=profile.id,
                )
            )

    # Connections whose most recent test failed in the last 24 hours.
    since = utcnow() - timedelta(hours=24)
    for log, profile in _latest_tests(db, 50):
        if log.status != "failed" or log.tested_at < since:
            continue
        failures = (
            db.scalar(
                select(func.count()).where(
                    ConnectionTestLog.profile_id == profile.id,
                    ConnectionTestLog.status == "failed",
                    ConnectionTestLog.tested_at >= since,
                )
            )
            or 0
        )
        errors.append(
            AttentionItem(
                severity="error",
                title=f"{profile.profile_code} failed its last connection test",
                detail=f"{log.error_code or 'Failed'} · {failures} failed test(s) in 24 h.",
                resource_type="profile",
                resource_id=profile.id,
            )
        )

    # Tokens about to expire.
    expiring = db.scalars(
        select(ClientApiToken)
        .where(
            ClientApiToken.revoked_at.is_(None),
            ClientApiToken.expires_at.is_not(None),
            ClientApiToken.expires_at > utcnow(),
            ClientApiToken.expires_at <= utcnow() + timedelta(days=30),
        )
        .order_by(ClientApiToken.expires_at)
    ).all()
    if expiring:
        names = ", ".join(f"{t.client.client_code} {t.token_name}" for t in expiring[:3])
        more = f" and {len(expiring) - 3} more" if len(expiring) > 3 else ""
        warnings.append(
            AttentionItem(
                severity="warn",
                title=f"{len(expiring)} client token(s) expire within 30 days",
                detail=f"{names}{more}.",
                resource_type="tokens",
            )
        )

    # Suppliers that have connections but no installed adapter.
    rows = db.execute(
        select(Supplier, func.count(SupplierApiProfile.id))
        .join(SupplierApiProfile, SupplierApiProfile.supplier_id == Supplier.id)
        .where(Supplier.status == "active")
        .group_by(Supplier.id)
    ).all()
    for supplier, count in rows:
        if get_contract(supplier.slug) is None:
            warnings.append(
                AttentionItem(
                    severity="warn",
                    title=f"{supplier.supplier_name} has {count} connection(s) but no adapter",
                    detail="Calls fail with ENDPOINT_CONFIGURATION_ERROR until it is installed.",
                    resource_type="supplier",
                    resource_id=supplier.id,
                )
            )
    return (errors + warnings)[:MAX_ATTENTION]


def _system(db: Session) -> SystemInfo:
    settings = get_settings()
    try:
        revision = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception:  # table missing in odd setups; never fail the dashboard
        revision = None
    try:
        key_version: str | None = get_keyring().active_version
    except EncryptionConfigError:
        key_version = None
    bind = db.get_bind()
    return SystemInfo(
        environment=settings.environment,
        version=settings.app_version,
        database=bind.dialect.name,
        schema_revision=str(revision) if revision else None,
        active_key_version=key_version,
    )


def detail(db: Session) -> DashboardDetail:
    base = summary(db)
    installed = sum(1 for s in db.scalars(select(Supplier)) if get_contract(s.slug) is not None)
    health = [
        HealthRow(
            profile_id=profile.id,
            profile_code=profile.profile_code,
            client_code=profile.client.client_code,
            supplier_slug=profile.supplier.slug,
            supplier_name=profile.supplier.supplier_name,
            environment=profile.environment,
            status=log.status,
            error_code=log.error_code,
            latency_ms=log.latency_ms,
            tested_at=log.tested_at,
        )
        for log, profile in _latest_tests(db, 6)
    ]
    return DashboardDetail(
        **base.model_dump(),
        adapters_installed=installed,
        attention=_attention(db),
        health=health,
        system=_system(db),
    )
