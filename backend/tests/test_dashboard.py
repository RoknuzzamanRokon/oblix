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
