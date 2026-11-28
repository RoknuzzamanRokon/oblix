from sqlalchemy import select

from app.db.models.audit import AuditLog

from .helpers import login, make_admin

URL = "/api/v1/admin/clients"


def _admin_client(client, db, roles=None):
    make_admin(db, "root@example.com", roles=roles)
    return login(client)


def test_create_get_and_list_clients(client, db):
    csrf = _admin_client(client, db)
    h = {"X-CSRF-Token": csrf}
    res = client.post(URL, json={"client_code": " xclient ", "client_name": "X Client"}, headers=h)
    assert res.status_code == 201, res.text
    created = res.json()
    assert created["client_code"] == "XCLIENT"
    assert created["status"] == "active"

    client.post(URL, json={"client_code": "YCLIENT", "client_name": "Y Travel"}, headers=h)
    client.post(
        URL, json={"client_code": "ZETA", "client_name": "Zeta", "status": "suspended"}, headers=h
    )

    assert client.get(f"{URL}/{created['id']}").json()["client_name"] == "X Client"

    page = client.get(URL).json()
    assert page["total"] == 3
    assert [c["client_code"] for c in page["items"]] == ["XCLIENT", "YCLIENT", "ZETA"]

    assert client.get(URL, params={"search": "travel"}).json()["total"] == 1
    assert (
        client.get(URL, params={"status": "suspended"}).json()["items"][0]["client_code"] == "ZETA"
    )
    assert client.get(URL, params={"search": "%"}).json()["total"] == 0  # wildcard escaped


def test_duplicate_code_conflict(client, db):
    h = {"X-CSRF-Token": _admin_client(client, db)}
    client.post(URL, json={"client_code": "XCLIENT", "client_name": "X"}, headers=h)
    res = client.post(URL, json={"client_code": "xclient", "client_name": "X2"}, headers=h)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CONFLICT"


def test_invalid_code_rejected(client, db):
    h = {"X-CSRF-Token": _admin_client(client, db)}
    for bad in ["x", "has space", "émoji", "-LEADING"]:
        res = client.post(URL, json={"client_code": bad, "client_name": "X"}, headers=h)
        assert res.status_code == 422, bad


def test_update_and_status_change_are_audited(client, db):
    h = {"X-CSRF-Token": _admin_client(client, db)}
    cid = client.post(URL, json={"client_code": "XCLIENT", "client_name": "X"}, headers=h).json()[
        "id"
    ]

    res = client.patch(f"{URL}/{cid}", json={"client_name": "X Client Ltd"}, headers=h)
    assert res.json()["client_name"] == "X Client Ltd"
    res = client.patch(f"{URL}/{cid}", json={"status": "disabled"}, headers=h)
    assert res.json()["status"] == "disabled"
    # no-op patch creates no audit entry
    client.patch(f"{URL}/{cid}", json={"status": "disabled"}, headers=h)
    # code is immutable: unknown fields are ignored, code unchanged
    client.patch(f"{URL}/{cid}", json={"client_code": "HACK"}, headers=h)
    assert client.get(f"{URL}/{cid}").json()["client_code"] == "XCLIENT"

    rows = db.scalars(
        select(AuditLog).where(AuditLog.resource_type == "client").order_by(AuditLog.id)
    ).all()
    assert [r.action for r in rows] == ["client.created", "client.updated", "client.status_changed"]
    assert rows[2].safe_metadata == {"changes": {"status": {"from": "active", "to": "disabled"}}}
    assert all(r.client_id == cid for r in rows)


def test_null_name_rejected(client, db):
    h = {"X-CSRF-Token": _admin_client(client, db)}
    cid = client.post(URL, json={"client_code": "XCLIENT", "client_name": "X"}, headers=h).json()[
        "id"
    ]
    assert client.patch(f"{URL}/{cid}", json={"client_name": None}, headers=h).status_code == 422


def test_not_found(client, db):
    _admin_client(client, db)
    assert client.get(f"{URL}/999").json()["error"]["code"] == "NOT_FOUND"


def test_read_only_cannot_write(client, db):
    csrf = _admin_client(client, db, roles=["read_only"])
    assert client.get(URL).status_code == 200
    res = client.post(
        URL, json={"client_code": "X1", "client_name": "X"}, headers={"X-CSRF-Token": csrf}
    )
    assert res.status_code == 403


def test_write_requires_csrf(client, db):
    _admin_client(client, db)
    res = client.post(URL, json={"client_code": "X1", "client_name": "X"})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "CSRF_FAILED"


def test_list_includes_usage_counts(client, db):
    from datetime import timedelta

    from app.db.base import utcnow

    from .helpers import make_client, make_profile, make_supplier, make_token

    _admin_client(client, db)
    x = make_client(db, "XCLIENT")
    make_client(db, "YCLIENT")
    s = make_supplier(db, "ACME")
    make_profile(db, x, s, "XP")
    make_profile(db, x, s, "XPROD", environment="production")
    make_token(db, x)
    make_token(db, x, revoked=True)
    make_token(db, x, expires_at=utcnow() - timedelta(days=1))

    items = {c["client_code"]: c for c in client.get(URL).json()["items"]}
    assert items["XCLIENT"]["usage"] == {
        "connection_count": 2,
        "production_connection_count": 1,
        "active_token_count": 1,
        "last_used_at": None,
    }
    assert items["YCLIENT"]["usage"]["connection_count"] == 0
    assert items["YCLIENT"]["usage"]["active_token_count"] == 0
