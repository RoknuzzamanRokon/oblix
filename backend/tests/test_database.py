from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import Column, ForeignKey, MetaData, Table, inspect, select, text
from sqlalchemy.exc import IntegrityError, StatementError

from alembic import command
from app.db.base import BigIntType, UTCDateTime
from app.db.session import build_engine

from .conftest import alembic_config


def test_alembic_creates_fresh_sqlite_database(tmp_path):
    url = f"sqlite:///{tmp_path / 'fresh.db'}"
    command.upgrade(alembic_config(url), "head")
    engine = build_engine(url)
    try:
        assert "alembic_version" in inspect(engine).get_table_names()
    finally:
        engine.dispose()


def test_alembic_downgrade_and_upgrade_roundtrip(tmp_path):
    cfg = alembic_config(f"sqlite:///{tmp_path / 'roundtrip.db'}")
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_sqlite_foreign_keys_enabled(engine):
    with engine.connect() as conn:
        assert conn.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_sqlite_foreign_key_violation_rejected(engine):
    md = MetaData()
    parent = Table("t_parent", md, Column("id", BigIntType, primary_key=True))
    child = Table(
        "t_child",
        md,
        Column("id", BigIntType, primary_key=True),
        Column("parent_id", BigIntType, ForeignKey("t_parent.id"), nullable=False),
    )
    md.create_all(engine)
    with engine.begin() as conn:
        conn.execute(parent.insert().values(id=1))
        conn.execute(child.insert().values(id=1, parent_id=1))
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(child.insert().values(id=2, parent_id=999))


def test_utc_datetime_roundtrip(engine):
    md = MetaData()
    tbl = Table(
        "t_times",
        md,
        Column("id", BigIntType, primary_key=True),
        Column("at", UTCDateTime()),
    )
    md.create_all(engine)
    dhaka = timezone(timedelta(hours=6))
    local = datetime(2026, 11, 25, 18, 0, tzinfo=dhaka)
    with engine.begin() as conn:
        conn.execute(tbl.insert().values(id=1, at=local))
    with engine.connect() as conn:
        value = conn.execute(select(tbl.c.at)).scalar_one()
    assert value.tzinfo == UTC
    assert value == datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


def test_naive_datetime_rejected(engine):
    md = MetaData()
    tbl = Table(
        "t_naive", md, Column("id", BigIntType, primary_key=True), Column("at", UTCDateTime())
    )
    md.create_all(engine)
    with pytest.raises(StatementError), engine.begin() as conn:
        conn.execute(tbl.insert().values(id=1, at=datetime(2026, 1, 1)))


def test_readiness_endpoint(client):
    res = client.get("/api/v1/health/ready")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_models_match_migrations(tmp_path):
    """Fails if a model changed without a matching Alembic migration."""
    cfg = alembic_config(f"sqlite:///{tmp_path / 'check.db'}")
    command.upgrade(cfg, "head")
    command.check(cfg)
