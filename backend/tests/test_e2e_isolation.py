"""End-to-end: everything configured through the admin API, then two consuming apps call
the same supplier through OBLIX. Proves tenant isolation and that secrets never leak."""

import base64
import json

import httpx
import pytest
import respx
from sqlalchemy import select

from app.db.models.audit import AuditLog
from app.db.models.credential import SupplierCredential

from .helpers import login, make_admin

MOCK = "https://mock-supplier.test"
ACCOUNTS = {"x-user": ("x-pass-SECRET", "XA"), "y-user": ("y-pass-SECRET", "YA")}


def supplier_side(request: httpx.Request) -> httpx.Response:
    """Fake supplier: checks Basic auth + agency header like scripts/mock_supplier.py."""
    auth = request.headers.get("authorization", "")
    user, _, password = base64.b64decode(auth.removeprefix("Basic ")).decode().partition(":")
    expected = ACCOUNTS.get(user)
    if not expected or expected[0] != password:
        return httpx.Response(401)
    if request.headers.get("x-agency-code") != expected[1]:
        return httpx.Response(403)
    body = json.loads(request.content or b"{}")
    return httpx.Response(200, json={"agency": expected[1], "echo": body})


@pytest.fixture
def world(client, db):
    make_admin(db)
    h = {"X-CSRF-Token": login(client)}
    api = "/api/v1/admin"

    def ok(res, code=200):
        assert res.status_code == code, res.text
        return res.json()

    sup = ok(
        client.post(
            f"{api}/suppliers",
            json={
                "supplier_code": "MOCK",
                "supplier_name": "Mock Supplier",
                "capabilities": [
                    {"capability_code": "availability"},
                    {"capability_code": "booking"},
                ],
                "allowed_hosts": [{"host": "mock-supplier.test"}],
            },
            headers=h,
        ),
        201,
    )
    tokens, profiles, clients = {}, {}, {}
    for code, user in (("XCLIENT", "x-user"), ("YCLIENT", "y-user")):
        c = ok(
            client.post(
                f"{api}/clients", json={"client_code": code, "client_name": code}, headers=h
            ),
            201,
        )
        p = ok(
            client.post(
                f"{api}/profiles",
                json={
                    "client_id": c["id"],
                    "supplier_id": sup["id"],
                    "profile_code": f"{code}-MOCK",
                    "profile_name": f"{code} mock",
                    "environment": "sandbox",
                    "base_url": MOCK,
                    "retry_limit": 0,
                },
                headers=h,
            ),
            201,
        )
        password, agency = ACCOUNTS[user]
        ok(
            client.put(
                f"{api}/profiles/{p['id']}/credentials",
                json={
                    "credentials": [
                        {
                            "credential_key": "username",
                            "value": user,
                            "credential_type": "username",
                        },
                        {
                            "credential_key": "password",
                            "value": password,
                            "credential_type": "password",
                        },
                        {"credential_key": "agency_code", "value": agency},
                    ]
                },
                headers=h,
            )
        )
        assert ok(client.get(f"{api}/profiles/{p['id']}/readiness"))["ready"] is True
        t = ok(
            client.post(
                f"{api}/clients/{c['id']}/tokens",
                json={
                    "token_name": f"{code} app",
                    "environment": "sandbox",
                    "scopes": ["connections:read", "ops:availability", "ops:booking"],
                },
                headers=h,
            ),
            201,
        )
        tokens[code], profiles[code], clients[code] = t, p, c
    return {"h": h, "supplier": sup, "tokens": tokens, "profiles": profiles, "clients": clients}


def call(client, token, op="availability", body=None):
    return client.post(
        f"/api/v1/connections/mock/{op}",
        json=body or {"hotel_id": ["H1"]},
        headers={"Authorization": f"Bearer {token['raw_token']}"},
    )


@respx.mock
def test_two_clients_same_supplier_are_isolated(client, db, world, capsys):
    respx.route(host="mock-supplier.test").mock(side_effect=supplier_side)
    x = call(client, world["tokens"]["XCLIENT"]).json()
    y = call(client, world["tokens"]["YCLIENT"]).json()
    assert x["data"]["agency"] == "XA" and x["profile_code"] == "XCLIENT-MOCK"
    assert y["data"]["agency"] == "YA" and y["profile_code"] == "YCLIENT-MOCK"

    # Identity in the body is ignored: X stays X.
    spoof = call(
        client,
        world["tokens"]["XCLIENT"],
        body={"client_id": world["clients"]["YCLIENT"]["id"], "client_code": "YCLIENT"},
    )
    assert spoof.json()["data"]["agency"] == "XA"

    # Secrets never appear in responses, logs, audit or as plaintext in the DB.
    everything = json.dumps([x, y, spoof.json()]) + capsys.readouterr().out
    everything += json.dumps([a.safe_metadata for a in db.scalars(select(AuditLog))])
    everything += " ".join(c.encrypted_value for c in db.scalars(select(SupplierCredential)))
    for secret in ("x-pass-SECRET", "y-pass-SECRET", world["tokens"]["XCLIENT"]["raw_token"]):
        assert secret not in everything


@respx.mock
def test_revocation_and_disabling_block_access(client, world):
    respx.route(host="mock-supplier.test").mock(side_effect=supplier_side)
    h, api = world["h"], "/api/v1/admin"
    x_token = world["tokens"]["XCLIENT"]
    assert call(client, x_token).status_code == 200

    client.patch(
        f"{api}/profiles/{world['profiles']['XCLIENT']['id']}",
        json={"status": "disabled"},
        headers=h,
    )
    assert call(client, x_token).json()["error"]["code"] == "SUPPLIER_CONNECTION_DISABLED"
    client.patch(
        f"{api}/profiles/{world['profiles']['XCLIENT']['id']}", json={"status": "active"}, headers=h
    )

    client.patch(
        f"{api}/suppliers/{world['supplier']['id']}", json={"status": "disabled"}, headers=h
    )
    assert call(client, x_token).json()["error"]["code"] == "SUPPLIER_DISABLED"
    client.patch(f"{api}/suppliers/{world['supplier']['id']}", json={"status": "active"}, headers=h)

    client.patch(
        f"{api}/clients/{world['clients']['XCLIENT']['id']}",
        json={"status": "suspended"},
        headers=h,
    )
    assert call(client, x_token).json()["error"]["code"] == "CLIENT_DISABLED"
    client.patch(
        f"{api}/clients/{world['clients']['XCLIENT']['id']}", json={"status": "active"}, headers=h
    )

    client.post(f"{api}/tokens/{x_token['token']['id']}/revoke", headers=h)
    assert call(client, x_token).json()["error"]["code"] == "TOKEN_REVOKED"

    # Y is unaffected throughout.
    assert call(client, world["tokens"]["YCLIENT"]).json()["data"]["agency"] == "YA"


@respx.mock
def test_wrong_supplier_credentials_surface_as_auth_failure(client, world):
    respx.route(host="mock-supplier.test").mock(side_effect=supplier_side)
    h = world["h"]
    pid = world["profiles"]["XCLIENT"]["id"]
    client.put(
        f"/api/v1/admin/profiles/{pid}/credentials",
        json={"credentials": [{"credential_key": "password", "value": "wrong"}]},
        headers=h,
    )
    res = call(client, world["tokens"]["XCLIENT"])
    assert res.status_code == 502 and res.json()["error"]["code"] == "SUPPLIER_AUTH_FAILED"


def test_unconfigured_supplier_for_client(client, db, world):
    h = world["h"]
    other = client.post(
        "/api/v1/admin/suppliers",
        json={"supplier_code": "OTHER", "supplier_name": "Other", "slug": "mock2"},
        headers=h,
    )
    assert other.status_code == 201
    res = client.post(
        "/api/v1/connections/mock2/availability",
        json={},
        headers={"Authorization": f"Bearer {world['tokens']['XCLIENT']['raw_token']}"},
    )
    assert res.json()["error"]["code"] == "SUPPLIER_CONNECTION_NOT_CONFIGURED"


def test_client_connection_listing_is_isolated(client, world):
    res = client.get(
        "/api/v1/client/connections",
        headers={"Authorization": f"Bearer {world['tokens']['YCLIENT']['raw_token']}"},
    )
    codes = [c["profile_code"] for c in res.json()["connections"]]
    assert codes == ["YCLIENT-MOCK"]
