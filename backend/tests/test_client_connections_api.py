import httpx
import pytest
import respx

from .helpers import bearer, make_client, make_profile, make_supplier, make_token, set_credentials

pytestmark = pytest.mark.usefixtures("acme_adapter")


def _world(db):
    acme = make_supplier(
        db, "ACME", hosts=["api.acme.test"], ops=["availability", "search", "booking"]
    )
    x = make_client(db, "XCLIENT")
    p = make_profile(db, x, acme, "X-MAIN")
    p.base_url = "https://api.acme.test"
    backup = make_profile(db, x, acme, "X-BACKUP", default=False, priority=500)
    backup.base_url = "https://api.acme.test"
    db.commit()
    for prof in (p, backup):
        set_credentials(db, prof, {"agency_code": "XA", "username": "u", "password": "p"})
    return x


def test_list_connections(client, db):
    x = _world(db)
    token = make_token(db, x, scopes=["connections:read", "ops:availability"])
    res = client.get("/api/v1/client/connections", headers=bearer(token))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["client_code"] == "XCLIENT" and body["environment"] == "sandbox"
    conns = {c["profile_code"]: c for c in body["connections"]}
    assert conns["X-MAIN"]["selected"] is True and conns["X-BACKUP"]["selected"] is False
    assert conns["X-MAIN"]["operations"] == ["availability"]  # limited by token scopes
    assert "api.acme.test" not in res.text and "password" not in res.text


def test_get_connection_and_errors(client, db):
    x = _world(db)
    token = make_token(db, x)
    res = client.get("/api/v1/client/connections/ACME", headers=bearer(token))
    assert res.json()["profile_code"] == "X-MAIN"
    assert (
        client.get("/api/v1/client/connections/nope", headers=bearer(token)).json()["error"]["code"]
        == "SUPPLIER_NOT_FOUND"
    )
    no_scope = make_token(db, x, scopes=["ops:availability"])
    assert client.get("/api/v1/client/connections", headers=bearer(no_scope)).status_code == 403


@respx.mock
def test_run_operation_envelope(client, db):
    x = _world(db)
    respx.post("https://api.acme.test/v1/availability").mock(
        return_value=httpx.Response(200, json={"hotels": [{"id": "JP10010549"}]})
    )
    res = client.post(
        "/api/v1/connections/acme/availability",
        json={"country_code": "JP", "hotel_id": ["JP10010549"]},
        headers=bearer(make_token(db, x)),
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["success"] is True
    assert body["supplier"] == "acme" and body["operation"] == "availability"
    assert body["profile_code"] == "X-MAIN" and body["environment"] == "sandbox"
    assert body["data"] == {"hotels": [{"id": "JP10010549"}]}
    assert body["meta"]["supplier_status"] == 200 and body["meta"]["request_id"]


def test_unknown_operation_and_scope(client, db):
    x = _world(db)
    assert (
        client.post(
            "/api/v1/connections/acme/teleport", json={}, headers=bearer(make_token(db, x))
        ).status_code
        == 422
    )
    res = client.post("/api/v1/connections/acme/search", json={}, headers=bearer(make_token(db, x)))
    assert res.json()["error"]["code"] == "INSUFFICIENT_SCOPE"
    assert client.post("/api/v1/connections/acme/availability", json={}).status_code == 401


@respx.mock
def test_supplier_failure_mapped(client, db):
    x = _world(db)
    respx.post("https://api.acme.test/v1/availability").mock(
        return_value=httpx.Response(401, text="bad creds u:p")
    )
    res = client.post(
        "/api/v1/connections/acme/availability", json={}, headers=bearer(make_token(db, x))
    )
    assert res.status_code == 502
    assert res.json()["error"]["code"] == "SUPPLIER_AUTH_FAILED"
    assert "bad creds" not in res.text


@respx.mock
def test_booking_idempotency(client, db):
    x = _world(db)
    route = respx.post("https://api.acme.test/v1/bookings").mock(
        return_value=httpx.Response(200, json={"booking_ref": "BK1"})
    )
    h = {**bearer(make_token(db, x, scopes=["ops:booking"])), "Idempotency-Key": "order-123"}
    first = client.post("/api/v1/connections/acme/booking", json={"room": 1}, headers=h)
    second = client.post("/api/v1/connections/acme/booking", json={"room": 1}, headers=h)
    assert first.status_code == second.status_code == 200
    assert second.json()["data"] == {"booking_ref": "BK1"}
    assert second.json()["meta"]["idempotent_replay"] is True
    assert route.call_count == 1

    conflict = client.post("/api/v1/connections/acme/booking", json={"room": 2}, headers=h)
    assert conflict.status_code == 409


@respx.mock
def test_failed_booking_not_stored_for_idempotency(client, db):
    x = _world(db)
    route = respx.post("https://api.acme.test/v1/bookings").mock(
        side_effect=[httpx.Response(500), httpx.Response(200, json={"booking_ref": "BK2"})]
    )
    h = {**bearer(make_token(db, x, scopes=["ops:booking"])), "Idempotency-Key": "k-2"}
    assert client.post("/api/v1/connections/acme/booking", json={}, headers=h).status_code == 502
    ok = client.post("/api/v1/connections/acme/booking", json={}, headers=h)
    assert ok.status_code == 200 and route.call_count == 2
