from datetime import timedelta

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient

from app.api.deps import require_scope
from app.core.tokens import generate_token
from app.db.base import utcnow
from app.db.enums import ClientScope
from app.db.models.token import ClientApiToken

from .helpers import bearer, make_client, make_token

ME = "/api/v1/client/me"


def test_valid_token_identifies_client(client, db):
    x = make_client(db, "XCLIENT")
    raw = make_token(db, x)
    res = client.get(ME, headers=bearer(raw))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["client_code"] == "XCLIENT"
    assert body["environment"] == "sandbox"
    assert body["token"]["display_prefix"] in raw
    assert raw not in res.text


def test_each_token_maps_to_its_own_client(client, db):
    x, y = make_client(db, "XCLIENT"), make_client(db, "YCLIENT")
    raw_x, raw_y = make_token(db, x), make_token(db, y)
    assert client.get(ME, headers=bearer(raw_x)).json()["client_code"] == "XCLIENT"
    assert client.get(ME, headers=bearer(raw_y)).json()["client_code"] == "YCLIENT"


@pytest.mark.parametrize(
    "header",
    [
        None,
        "",
        "Bearer",
        "Basic abc",
        "Bearer not-a-token",
        "Bearer oblix_sandbox_abcdefgh_" + "A" * 43,  # well-formed but unknown
    ],
)
def test_invalid_tokens_rejected(client, db, header):
    make_client(db)
    headers = {} if header is None else {"Authorization": header}
    res = client.get(ME, headers=headers)
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "INVALID_CLIENT_TOKEN"
    assert res.headers["www-authenticate"].startswith("Bearer")


def test_expired_token_rejected(client, db):
    raw = make_token(db, make_client(db), expires_at=utcnow() - timedelta(seconds=1))
    res = client.get(ME, headers=bearer(raw))
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_revoked_token_rejected(client, db):
    raw = make_token(db, make_client(db), revoked=True)
    res = client.get(ME, headers=bearer(raw))
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "TOKEN_REVOKED"


@pytest.mark.parametrize("status", ["suspended", "disabled"])
def test_inactive_client_rejected(client, db, status):
    raw = make_token(db, make_client(db, status=status))
    res = client.get(ME, headers=bearer(raw))
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "CLIENT_DISABLED"


def test_environment_in_token_must_match_record(client, db):
    x = make_client(db)
    raw = make_token(db, x, environment="sandbox")
    forged = raw.replace("oblix_sandbox_", "oblix_production_", 1)
    assert client.get(ME, headers=bearer(forged)).status_code == 401


def test_token_hashed_with_other_pepper_rejected(client, db, monkeypatch):
    from pydantic import SecretStr

    from app.core.config import get_settings

    x = make_client(db)
    monkeypatch.setattr(get_settings(), "token_pepper", SecretStr("another-pepper-" + "z" * 40))
    raw = make_token(db, x)
    monkeypatch.undo()
    assert client.get(ME, headers=bearer(raw)).status_code == 401


def test_last_used_updated(client, db):
    raw = make_token(db, make_client(db))
    client.get(ME, headers=bearer(raw))
    row = db.query(ClientApiToken).one()
    db.refresh(row)
    assert row.last_used_at is not None


def test_scope_enforcement(app, db):
    @app.get("/test-scope")
    def _scoped(ctx=Depends(require_scope(ClientScope.BOOKING))):
        return {"client": ctx.client.client_code}

    x = make_client(db)
    with TestClient(app, raise_server_exceptions=False) as c:
        denied = c.get(
            "/test-scope", headers=bearer(make_token(db, x, scopes=["ops:availability"]))
        )
        assert denied.status_code == 403
        assert denied.json()["error"]["code"] == "INSUFFICIENT_SCOPE"
        ok = c.get("/test-scope", headers=bearer(make_token(db, x, scopes=["ops:booking"])))
        assert ok.status_code == 200


def test_raw_token_not_logged(client, db, capsys):
    raw = make_token(db, make_client(db))
    client.get(ME, headers=bearer(raw))
    client.get(ME, headers=bearer(raw[:-1] + ("A" if raw[-1] != "A" else "B")))
    out = capsys.readouterr().out
    secret = raw.split("_", 3)[3]
    assert secret not in out


def test_generate_token_format():
    t = generate_token("production")
    assert t.raw.startswith("oblix_production_")
    assert len(t.raw.split("_", 3)[3]) == 43
