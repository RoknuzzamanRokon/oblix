from datetime import timedelta

from sqlalchemy import select

from app.core.rate_limit import SlidingWindowLimiter
from app.db.base import utcnow
from app.db.models.iam import AdminSession, AdminUser

from .helpers import PASSWORD, login, make_admin

LOGIN = "/api/v1/admin/auth/login"
ME = "/api/v1/admin/auth/me"
LOGOUT = "/api/v1/admin/auth/logout"


def test_login_sets_cookies_and_me_returns_permissions(client, db):
    make_admin(db)
    res = client.post(LOGIN, json={"email": "ROOT@example.com", "password": PASSWORD})
    assert res.status_code == 200
    body = res.json()
    assert body["admin"]["email"] == "root@example.com"
    assert "admins.write" in body["admin"]["permissions"]
    set_cookie = res.headers.get_list("set-cookie")
    session_cookie = next(c for c in set_cookie if c.startswith("oblix_session="))
    assert "HttpOnly" in session_cookie
    assert "SameSite=lax" in session_cookie
    assert res.headers["cache-control"] == "no-store"

    me = client.get(ME)
    assert me.status_code == 200
    assert me.json()["roles"] == ["super_admin"]


def test_session_token_stored_only_as_hash(client, db):
    make_admin(db)
    login(client)
    raw = client.cookies.get("oblix_session")
    row = db.scalar(select(AdminSession))
    assert raw and row.session_hash != raw and len(row.session_hash) == 64


def test_wrong_password_and_unknown_email_look_identical(client, db):
    make_admin(db)
    a = client.post(LOGIN, json={"email": "root@example.com", "password": "nope-nope-nope"})
    b = client.post(LOGIN, json={"email": "ghost@example.com", "password": "nope-nope-nope"})
    assert a.status_code == b.status_code == 401
    assert a.json()["error"] == b.json()["error"]
    assert a.json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_account_locks_after_repeated_failures(client, db):
    make_admin(db)
    for _ in range(5):
        client.post(LOGIN, json={"email": "root@example.com", "password": "wrong-password-x"})
    res = client.post(LOGIN, json={"email": "root@example.com", "password": PASSWORD})
    assert res.status_code == 401
    admin = db.scalar(select(AdminUser))
    db.refresh(admin)
    assert admin.locked_until is not None

    admin.locked_until = utcnow() - timedelta(seconds=1)
    db.commit()
    assert (
        client.post(LOGIN, json={"email": "root@example.com", "password": PASSWORD}).status_code
        == 200
    )


def test_ip_rate_limit(client, app, db):
    make_admin(db)
    app.state.login_limiter = SlidingWindowLimiter(3, 60)
    for _ in range(3):
        client.post(LOGIN, json={"email": "x@example.com", "password": "whatever-123"})
    res = client.post(LOGIN, json={"email": "root@example.com", "password": PASSWORD})
    assert res.status_code == 429
    assert res.json()["error"]["code"] == "RATE_LIMITED"
    assert int(res.headers["retry-after"]) > 0


def test_me_requires_session(client):
    res = client.get(ME)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "NOT_AUTHENTICATED"


def test_logout_requires_csrf_then_revokes(client, db):
    make_admin(db)
    csrf = login(client)
    no_csrf = client.post(LOGOUT)
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_FAILED"
    bad_csrf = client.post(LOGOUT, headers={"X-CSRF-Token": "forged"})
    assert bad_csrf.status_code == 403

    ok = client.post(LOGOUT, headers={"X-CSRF-Token": csrf})
    assert ok.status_code == 204
    assert client.get(ME).status_code == 401


def test_revoked_session_cannot_be_replayed(client, db):
    make_admin(db)
    csrf = login(client)
    token = client.cookies.get("oblix_session")
    client.post(LOGOUT, headers={"X-CSRF-Token": csrf})
    client.cookies.clear()
    client.cookies.set("oblix_session", token)
    res = client.get(ME)
    assert res.status_code == 401


def test_expired_and_idle_sessions_rejected(client, db):
    make_admin(db)
    login(client)
    session = db.scalar(select(AdminSession))
    session.last_seen_at = utcnow() - timedelta(hours=2)
    db.commit()
    assert client.get(ME).status_code == 401


def test_disabled_admin_is_logged_out(client, db):
    admin = make_admin(db)
    login(client)
    admin.status = "disabled"
    db.commit()
    assert client.get(ME).status_code == 401
    assert (
        client.post(LOGIN, json={"email": "root@example.com", "password": PASSWORD}).status_code
        == 401
    )


def test_rbac_read_only_cannot_list_admins(client, db):
    make_admin(db, "viewer@example.com", roles=["read_only"])
    login(client, "viewer@example.com")
    res = client.get("/api/v1/admin/admins")
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "PERMISSION_DENIED"
    assert res.json()["error"]["details"] == {"missing": ["admins.read"]}


def test_rbac_super_admin_can_list_admins_and_roles(client, db):
    make_admin(db)
    login(client)
    admins = client.get("/api/v1/admin/admins")
    assert admins.status_code == 200
    assert admins.json()[0]["email"] == "root@example.com"
    assert "password_hash" not in admins.text
    roles = client.get("/api/v1/admin/roles").json()
    assert {r["name"] for r in roles} == {"super_admin", "admin", "operator", "read_only"}


def test_password_never_logged(client, db, capsys):
    make_admin(db)
    client.post(LOGIN, json={"email": "root@example.com", "password": "Wr0ng-Secret-Value"})
    login(client)
    out = capsys.readouterr().out
    assert "Wr0ng-Secret-Value" not in out
    assert PASSWORD not in out
    assert client.cookies.get("oblix_session") not in out
