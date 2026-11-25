from sqlalchemy import func, select

from app.db.models.audit import AuditLog
from app.services import audit_service

from .helpers import PASSWORD, login, make_admin

AUDIT = "/api/v1/admin/audit-logs"


def test_login_success_failure_and_logout_are_audited(client, db):
    make_admin(db)
    client.post(
        "/api/v1/admin/auth/login", json={"email": "root@example.com", "password": "Wrong-pass-1!"}
    )
    client.post(
        "/api/v1/admin/auth/login", json={"email": "ghost@example.com", "password": "Wrong-pass-1!"}
    )
    csrf = login(client)
    client.post("/api/v1/admin/auth/logout", headers={"X-CSRF-Token": csrf})

    actions = [a.action for a in db.scalars(select(AuditLog).order_by(AuditLog.id))]
    assert actions == [
        "admin.login.failed",
        "admin.login.failed",
        "admin.login.succeeded",
        "admin.logout",
    ]
    rows = db.scalars(select(AuditLog)).all()
    assert all(r.request_id for r in rows)
    text = " ".join(str(r.safe_metadata) for r in rows)
    assert "Wrong-pass-1!" not in text and PASSWORD not in text


def test_metadata_is_sanitized(db):
    make_admin(db)
    entry = audit_service.record(
        db,
        "credential.updated",
        actor_type="system",
        metadata={"credential_key": "password", "password": "p@ss", "note": "api_key=XYZ"},
    )
    db.commit()
    assert entry.safe_metadata["password"] == "***REDACTED***"
    assert entry.safe_metadata["credential_key"] == "***REDACTED***"
    assert "XYZ" not in entry.safe_metadata["note"]


def test_large_metadata_is_truncated(db):
    entry = audit_service.record(db, "x", metadata={"blob": "a" * 10_000})
    assert entry.safe_metadata == {"truncated": True, "keys": ["blob"]}


def test_audit_row_rolls_back_with_transaction(db):
    audit_service.record(db, "something.changed")
    db.rollback()
    assert db.scalar(select(func.count()).select_from(AuditLog)) == 0


def test_audit_api_requires_permission(client, db):
    make_admin(db, "op@example.com", roles=["operator"])
    login(client, "op@example.com")
    assert client.get(AUDIT).status_code == 403


def test_audit_api_filters_and_paginates(client, db):
    make_admin(db)
    for i in range(5):
        audit_service.record(
            db, "client.updated", resource_type="client", resource_id=i, client_id=7
        )
    audit_service.record(db, "supplier.created", resource_type="supplier", resource_id=1)
    db.commit()
    login(client)

    page = client.get(AUDIT, params={"action": "client.", "page_size": 2}).json()
    assert page["total"] == 5
    assert len(page["items"]) == 2
    assert page["items"][0]["resource_id"] == "4"  # newest first

    by_client = client.get(AUDIT, params={"client_id": 7, "page": 3, "page_size": 2}).json()
    assert len(by_client["items"]) == 1

    since = client.get(AUDIT, params={"created_from": "2000-01-01T00:00:00"}).json()
    assert since["total"] >= 6

    assert client.get(AUDIT, params={"page_size": 1000}).status_code == 422
