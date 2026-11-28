import json
from datetime import timedelta

from sqlalchemy import select

from app.core.tokens import hash_token, parse_token
from app.db.base import utcnow
from app.db.models.audit import AuditLog
from app.db.models.token import ClientApiToken

from .helpers import login, make_admin


def _setup(client, db, roles=None):
    make_admin(db, roles=roles)
    h = {"X-CSRF-Token": login(client)}
    if roles is None:
        cid = client.post(
            "/api/v1/admin/clients", json={"client_code": "XCLIENT", "client_name": "X"}, headers=h
        ).json()["id"]
    else:
        cid = None
    return h, cid


def _create(client, h, cid, **overrides):
    body = {
        "token_name": "Mapping Panel",
        "environment": "sandbox",
        "scopes": ["ops:availability", "connections:read"],
        **overrides,
    }
    return client.post(f"/api/v1/admin/clients/{cid}/tokens", json=body, headers=h)


def test_create_token_shows_raw_once_and_stores_hash(client, db):
    h, cid = _setup(client, db)
    res = _create(client, h, cid)
    assert res.status_code == 201, res.text
    assert res.headers["cache-control"] == "no-store"
    body = res.json()
    raw = body["raw_token"]
    parsed = parse_token(raw)
    assert parsed and parsed.environment == "sandbox"
    meta = body["token"]
    assert meta["display_prefix"] == f"oblix_sandbox_{parsed.prefix}"
    assert meta["scopes"] == ["connections:read", "ops:availability"]
    assert meta["status"] == "active"
    assert meta["expires_at"] is not None  # default expiry applied

    row = db.scalar(select(ClientApiToken))
    assert row.token_hash == hash_token(raw)
    assert raw not in row.token_hash

    listed = client.get(f"/api/v1/admin/clients/{cid}/tokens")
    assert listed.status_code == 200
    assert raw not in listed.text
    assert listed.json()["items"][0]["id"] == meta["id"]


def test_never_expires_and_custom_expiry(client, db):
    h, cid = _setup(client, db)
    assert _create(client, h, cid, never_expires=True).json()["token"]["expires_at"] is None
    exp = _create(client, h, cid, expires_in_days=7).json()["token"]["expires_at"]
    assert exp.startswith(str((utcnow() + timedelta(days=7)).date()))


def test_invalid_scope_and_environment_rejected(client, db):
    h, cid = _setup(client, db)
    assert _create(client, h, cid, scopes=["admin:everything"]).status_code == 422
    assert _create(client, h, cid, scopes=[]).status_code == 422
    assert _create(client, h, cid, environment="staging").status_code == 422


def test_disabled_client_cannot_get_tokens(client, db):
    h, cid = _setup(client, db)
    client.patch(f"/api/v1/admin/clients/{cid}", json={"status": "disabled"}, headers=h)
    assert _create(client, h, cid).status_code == 422


def test_revoke_and_rotate(client, db):
    h, cid = _setup(client, db)
    first = _create(client, h, cid).json()
    tid = first["token"]["id"]

    rotated = client.post(f"/api/v1/admin/tokens/{tid}/rotate", headers=h)
    assert rotated.status_code == 200
    new = rotated.json()
    assert new["raw_token"] != first["raw_token"]
    assert new["token"]["rotated_from_id"] == tid
    assert new["token"]["scopes"] == first["token"]["scopes"]

    old = client.get(f"/api/v1/admin/tokens?client_id={cid}").json()["items"]
    statuses = {t["id"]: t["status"] for t in old}
    assert statuses[tid] == "revoked"
    assert statuses[new["token"]["id"]] == "active"

    assert client.post(f"/api/v1/admin/tokens/{tid}/rotate", headers=h).status_code == 409
    revoked = client.post(f"/api/v1/admin/tokens/{new['token']['id']}/revoke", headers=h)
    assert revoked.json()["status"] == "revoked"
    # Revoking twice is idempotent.
    assert (
        client.post(f"/api/v1/admin/tokens/{new['token']['id']}/revoke", headers=h).status_code
        == 200
    )

    active = client.get("/api/v1/admin/tokens", params={"active_only": True}).json()
    assert active["total"] == 0


def test_expired_status(client, db):
    h, cid = _setup(client, db)
    tid = _create(client, h, cid).json()["token"]["id"]
    row = db.get(ClientApiToken, tid)
    row.expires_at = utcnow() - timedelta(minutes=1)
    db.commit()
    items = client.get("/api/v1/admin/tokens").json()["items"]
    assert items[0]["status"] == "expired"


def test_token_operations_are_audited_without_secrets(client, db):
    h, cid = _setup(client, db)
    created = _create(client, h, cid).json()
    rotated = client.post(f"/api/v1/admin/tokens/{created['token']['id']}/rotate", headers=h).json()
    client.post(f"/api/v1/admin/tokens/{rotated['token']['id']}/revoke", headers=h)
    rows = db.scalars(
        select(AuditLog).where(AuditLog.resource_type == "client_api_token").order_by(AuditLog.id)
    ).all()
    assert [r.action for r in rows] == ["token.created", "token.rotated", "token.revoked"]
    dump = json.dumps([r.safe_metadata for r in rows])
    assert created["raw_token"] not in dump and rotated["raw_token"] not in dump
    assert created["token"]["display_prefix"] in dump
    assert all(r.client_id == cid for r in rows)


def test_raw_token_never_logged(client, db, capsys):
    h, cid = _setup(client, db)
    raw = _create(client, h, cid).json()["raw_token"]
    assert raw not in capsys.readouterr().out


def test_permissions(client, db):
    h, _ = _setup(client, db, roles=["operator"])
    assert client.get("/api/v1/admin/tokens").status_code == 200
    assert client.post("/api/v1/admin/clients/1/tokens", json={}, headers=h).status_code in (
        403,
        422,
    )
    res = client.post(
        "/api/v1/admin/clients/1/tokens",
        json={"token_name": "x", "environment": "sandbox", "scopes": ["ops:search"]},
        headers=h,
    )
    assert res.status_code == 403


def test_list_filters_by_status_and_search(client, db):
    from .helpers import make_client, make_token

    make_admin(db)
    login(client)
    x = make_client(db, "XCLIENT")
    make_token(db, x)
    make_token(db, x, revoked=True)
    make_token(db, x, expires_at=utcnow() - timedelta(days=1))
    url = "/api/v1/admin/tokens"
    assert client.get(url).json()["total"] == 3
    for status, expected in (("active", "active"), ("revoked", "revoked"), ("expired", "expired")):
        body = client.get(url, params={"status": status}).json()
        assert body["total"] == 1, status
        assert body["items"][0]["status"] == expected
    assert client.get(url, params={"status": "bogus"}).status_code == 422
    assert client.get(url, params={"search": "test"}).json()["total"] == 3
    assert client.get(url, params={"search": "nomatch"}).json()["total"] == 0
