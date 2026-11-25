from __future__ import annotations

import os

os.environ.setdefault("OBLIX_ENVIRONMENT", "test")
os.environ.setdefault("OBLIX_LOG_JSON", "true")

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def app() -> FastAPI:
    return create_app()


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
