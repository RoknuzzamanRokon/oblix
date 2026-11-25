from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import ErrorCode, OblixError
from app.main import create_app


class Payload(BaseModel):
    count: int
    password: str


def _app() -> FastAPI:
    app = create_app()

    @app.get("/boom-oblix")
    def boom_oblix():
        raise OblixError(
            ErrorCode.SUPPLIER_CONNECTION_NOT_CONFIGURED,
            "The requested supplier connection is not configured for this client.",
        )

    @app.get("/boom")
    def boom():
        raise RuntimeError("db password=hunter2 exploded")

    @app.post("/validate")
    def validate(p: Payload):
        return {"ok": True}

    return app


def test_not_found_uses_envelope(client):
    res = client.get("/api/v1/does-not-exist")
    assert res.status_code == 404
    body = res.json()
    assert body["success"] is False
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["request_id"]


def test_oblix_error_envelope():
    with TestClient(_app(), raise_server_exceptions=False) as c:
        res = c.get("/boom-oblix")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "SUPPLIER_CONNECTION_NOT_CONFIGURED"


def test_unhandled_error_does_not_leak(capsys):
    with TestClient(_app(), raise_server_exceptions=False) as c:
        res = c.get("/boom")
    assert res.status_code == 500
    body = res.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert "hunter2" not in res.text
    assert "RuntimeError" not in res.text
    assert body["request_id"] and res.headers["x-request-id"] == body["request_id"]
    out = capsys.readouterr().out
    assert "hunter2" not in out


def test_validation_error_does_not_echo_input():
    with TestClient(_app(), raise_server_exceptions=False) as c:
        res = c.post("/validate", json={"count": "not-a-number", "password": "s3cr3t-value"})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert "s3cr3t-value" not in res.text
    assert "not-a-number" not in res.text
