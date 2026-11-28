from datetime import timedelta

from app.db.base import utcnow
from app.db.models.connection_test import ConnectionTestLog

from .helpers import login, make_admin, make_client, make_profile, make_supplier, make_token


def test_dashboard_summary(client, db):
    admin = make_admin(db)
    login(client)
    x, y = make_client(db, "XCLIENT"), make_client(db, "YCLIENT", status="suspended")
    s = make_supplier(db, "ACME")
    p = make_profile(db, x, s, "XP")
    make_profile(db, y, s, "YP", environment="production")
    make_token(db, x)
    make_token(db, x, expires_at=utcnow() + timedelta(days=5))
    make_token(db, y, revoked=True)
    db.add(
        ConnectionTestLog(
            profile_id=p.id, tested_by=admin.id, status="failed", error_code="SUPPLIER_TIMEOUT"
        )
    )
    db.commit()

    body = client.get("/api/v1/admin/dashboard").json()
    assert body["clients"] == {"total": 2, "by_status": {"active": 1, "suspended": 1}}
    assert body["suppliers"]["total"] == 1
    assert body["connections_by_environment"] == {"production": 1, "sandbox": 1}
    assert body["active_tokens"] == 2
    assert body["tokens_expiring_30d"] == 1
    assert body["failed_tests_24h"][0]["error_code"] == "SUPPLIER_TIMEOUT"


def test_dashboard_attention_health_and_system(client, db, acme_adapter):
    admin = make_admin(db)
    login(client)
    x = make_client(db, "XCLIENT")
    acme = make_supplier(db, "ACME", hosts=["api.acme.test"])
    nobody = make_supplier(db, "NOADAPTER")
    p = make_profile(db, x, acme, "XP")
    p.base_url = "https://api.acme.test"
    make_profile(db, x, nobody, "XN")
    make_token(db, x, expires_at=utcnow() + timedelta(days=3))
    db.add(
        ConnectionTestLog(
            profile_id=p.id,
            tested_by=admin.id,
            status="failed",
            error_code="SUPPLIER_AUTH_FAILED",
            latency_ms=90,
        )
    )
    db.commit()

    body = client.get("/api/v1/admin/dashboard").json()
    titles = [a["title"] for a in body["attention"]]
    assert body["attention"][0]["severity"] == "error"
    assert titles[0] == "XP failed its last connection test"
    assert any(t.startswith("XP is missing agency_code") for t in titles)
    assert any("expire within 30 days" in t for t in titles)
    assert any(t.startswith("Noadapter has 1 connection") for t in titles)
    assert body["health"][0]["profile_code"] == "XP" and body["health"][0]["status"] == "failed"
    assert body["system"]["database"] == "sqlite"
    assert body["system"]["schema_revision"] is not None
    assert body["system"]["active_key_version"] == "test"
    assert body["adapters_installed"] == 1
