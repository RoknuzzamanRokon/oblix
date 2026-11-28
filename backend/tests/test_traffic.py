import httpx
import pytest
import respx
from sqlalchemy import select

from app.db.models.request_log import ClientRequestLog

from .helpers import (
    bearer,
    login,
    make_admin,
    make_client,
    make_profile,
    make_supplier,
    make_token,
    set_credentials,
)

pytestmark = pytest.mark.usefixtures("acme_adapter")


def _world(db):
    acme = make_supplier(db, "ACME", hosts=["api.acme.test"], ops=["availability", "search"])
    x = make_client(db, "XCLIENT")
    p = make_profile(db, x, acme, "X-MAIN")
    p.base_url = "https://api.acme.test"
    db.commit()
    set_credentials(db, p, {"agency_code": "XA", "username": "u", "password": "secret-pw"})
    return x, p


@respx.mock
def test_client_calls_are_logged_without_payloads(client, db):
    x, p = _world(db)
    token = make_token(db, x)
    respx.post("https://api.acme.test/v1/availability").mock(
        side_effect=[
            httpx.Response(200, json={"hotels": []}),
            httpx.Response(401, text="bad creds"),
        ]
    )
    url = "/api/v1/connections/acme/availability"
    assert (
        client.post(url, json={"hotel_id": ["H-SECRET-1"]}, headers=bearer(token)).status_code
        == 200
    )
    assert client.post(url, json={}, headers=bearer(token)).status_code == 502
    assert client.get("/api/v1/client/connections", headers=bearer(token)).status_code == 200
    assert (
        client.post("/api/v1/connections/acme/search", json={}, headers=bearer(token)).json()[
            "error"
        ]["code"]
        == "INSUFFICIENT_SCOPE"
    )

    rows = db.scalars(select(ClientRequestLog).order_by(ClientRequestLog.id)).all()
    assert [(r.operation, r.status, r.http_status) for r in rows] == [
        ("availability", "success", 200),
        ("availability", "failed", 502),
        ("list_connections", "success", 200),
        ("search", "failed", 403),
    ]
    ok, bad = rows[0], rows[1]
    assert ok.client_id == x.id and ok.profile_id == p.id and ok.supplier_status == 200
    assert ok.endpoint == url and ok.method == "POST" and ok.environment == "sandbox"
    assert bad.error_code == "SUPPLIER_AUTH_FAILED"
    dumped = " ".join(str(vars(r)) for r in rows)
    assert "H-SECRET-1" not in dumped and "secret-pw" not in dumped and token not in dumped


@respx.mock
def test_traffic_endpoint(client, db):
    x, _ = _world(db)
    y = make_client(db, "YCLIENT")
    token = make_token(db, x)
    respx.post("https://api.acme.test/v1/availability").mock(
        return_value=httpx.Response(200, json={})
    )
    for _ in range(3):
        client.post("/api/v1/connections/acme/availability", json={}, headers=bearer(token))
    client.post("/api/v1/connections/acme/search", json={}, headers=bearer(token))

    make_admin(db)
    login(client)
    body = client.get(f"/api/v1/admin/clients/{x.id}/traffic").json()
    assert body["summary"]["total"] == 4 and body["summary"]["failed"] == 1
    assert body["summary"]["success_rate"] == 0.75
    assert sum(body["summary"]["per_minute"]) == 4 and len(body["summary"]["per_minute"]) == 60
    assert len(body["events"]) == 4 and body["events"][0]["operation"] == "search"
    eps = {e["operation"]: e for e in body["endpoints"]}
    assert eps["availability"]["count"] == 3 and eps["availability"]["failed"] == 0
    assert eps["search"]["last_error_code"] == "INSUFFICIENT_SCOPE"
    assert body["apps"][0]["token_name"] == "test" and body["apps"][0]["count"] == 4
    assert body["apps"][0]["token_prefix"].startswith("oblix_sandbox_")
    assert body["problems"] == [
        {
            "error_code": "INSUFFICIENT_SCOPE",
            "operation": "search",
            "supplier_slug": "acme",
            "blocked_at_oblix": True,
            "count": 1,
            "last_at": body["problems"][0]["last_at"],
        }
    ]
    assert body["events"][0]["blocked_at_oblix"] is True
    assert body["events"][1]["blocked_at_oblix"] is False
    assert body["events"][0]["token_name"] == "test"
    prod = client.get(
        f"/api/v1/admin/clients/{x.id}/traffic", params={"environment": "production"}
    ).json()
    assert prod["summary"]["total"] == 0 and prod["events"] == [] and prod["latest_id"] is None

    latest = body["latest_id"]
    assert (
        client.get(f"/api/v1/admin/clients/{x.id}/traffic", params={"after_id": latest}).json()[
            "events"
        ]
        == []
    )
    assert client.get(f"/api/v1/admin/clients/{y.id}/traffic").json()["summary"]["total"] == 0
    assert client.get("/api/v1/admin/clients/9999/traffic").status_code == 404
    assert (
        client.get(
            f"/api/v1/admin/clients/{x.id}/traffic", params={"window_minutes": 1}
        ).status_code
        == 422
    )


def test_traffic_requires_admin_session(client, db):
    x = make_client(db, "XCLIENT")
    assert client.get(f"/api/v1/admin/clients/{x.id}/traffic").status_code == 401
    make_admin(db, roles=["read_only"])
    login(client)
    assert client.get(f"/api/v1/admin/clients/{x.id}/traffic").status_code == 200


def test_prune_removes_old_rows(db):
    from datetime import timedelta

    from app.db.base import utcnow
    from app.services.request_log_service import prune

    x = make_client(db, "XCLIENT")
    for age in (40, 10):
        db.add(
            ClientRequestLog(
                client_id=x.id,
                environment="sandbox",
                method="GET",
                endpoint="/api/v1/client/connections",
                operation="list_connections",
                status="success",
                http_status=200,
                latency_ms=5,
                attempts=0,
                created_at=utcnow() - timedelta(days=age),
            )
        )
    db.commit()
    assert prune(db, older_than_days=30) == 1
    assert len(db.scalars(select(ClientRequestLog)).all()) == 1


def test_blocked_at_oblix_classification():
    from app.services.request_log_service import blocked_at_oblix

    def row(code, supplier_status=None, status="failed"):
        return ClientRequestLog(error_code=code, supplier_status=supplier_status, status=status)

    assert blocked_at_oblix(row("INSUFFICIENT_SCOPE"))
    assert blocked_at_oblix(row("SUPPLIER_CONNECTION_NOT_CONFIGURED"))
    assert blocked_at_oblix(row("SUPPLIER_DISABLED"))
    assert not blocked_at_oblix(row("SUPPLIER_TIMEOUT"))
    assert not blocked_at_oblix(row("SUPPLIER_AUTH_FAILED"))
    assert not blocked_at_oblix(row("SUPPLIER_API_ERROR", supplier_status=500))
    assert not blocked_at_oblix(row(None, status="success"))
