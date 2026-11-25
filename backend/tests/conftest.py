from __future__ import annotations

import os

# Tests must not depend on a developer's backend/.env file.
os.environ["OBLIX_ENV_FILE"] = ""
os.environ.setdefault("OBLIX_ENVIRONMENT", "test")
os.environ.setdefault("OBLIX_LOG_JSON", "true")
# Fixed test-only key (never used outside the test suite).
os.environ.setdefault("OBLIX_ENCRYPTION_KEYS", "test:" + "A" * 43)
# Test hosts (*.test) do not resolve; DNS SSRF checks are unit-tested separately.
os.environ.setdefault("OBLIX_SSRF_DNS_CHECK", "false")
os.environ.setdefault("OBLIX_TOKEN_PEPPER", "test-pepper-0123456789-abcdefghijklmnopqrstuvwxyz")

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from alembic import command
from app.db.session import build_engine, get_db
from app.main import create_app

BACKEND_DIR = Path(__file__).resolve().parents[1]


def alembic_config(url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["configure_logger"] = False
    return cfg


@pytest.fixture(scope="session")
def migrated_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run all migrations once; each test gets a copy of the resulting file."""
    path = tmp_path_factory.mktemp("template") / "template.db"
    command.upgrade(alembic_config(f"sqlite:///{path}"), "head")
    return path


@pytest.fixture
def engine(tmp_path: Path, migrated_template: Path) -> Iterator[Engine]:
    db_file = tmp_path / "test.db"
    shutil.copy(migrated_template, db_file)
    eng = build_engine(f"sqlite:///{db_file}")
    yield eng
    eng.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    yield session
    session.close()


@pytest.fixture
def app(session_factory: sessionmaker[Session]) -> FastAPI:
    application = create_app()

    def _get_db() -> Iterator[Session]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    application.dependency_overrides[get_db] = _get_db
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def acme_adapter() -> Iterator[type]:
    from app.supplier_adapters import registry

    from .fakes import AcmeAdapter

    registry.register(AcmeAdapter)
    yield AcmeAdapter
    registry.unregister("acme")
