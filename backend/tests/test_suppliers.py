from sqlalchemy import select

from app.db.models.audit import AuditLog

from .helpers import login, make_admin

URL = "/api/v1/admin/suppliers"

TBO = {
    "supplier_code": "tbo",
    "supplier_name": "TBO Holidays",
    "capabilities": [
        {"capability_code": "availability"},
        {"capability_code": "booking", "is_supported": False, "notes": "later"},
    ],
    "allowed_hosts": [{"host": "API.TBOHolidays.com"}, {"host": "*.tbo.com", "note": "sandbox"}],
}


def _h(client, db, roles=None):
    make_admin(db, roles=roles)
    return {"X-CSRF-Token": login(client)}


def test_create_supplier_with_capabilities_and_hosts(client, db):
    h = _h(client, db)
    res = client.post(URL, json=TBO, headers=h)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["supplier_code"] == "TBO"
    assert body["slug"] == "tbo"
    assert {c["capability_code"]: c["is_supported"] for c in body["capabilities"]} == {
        "availability": True,
        "booking": False,
    }
    assert [h["host"] for h in body["allowed_hosts"]] == ["*.tbo.com", "api.tboholidays.com"]


def test_slug_and_code_uniqueness(client, db):
    h = _h(client, db)
    client.post(URL, json=TBO, headers=h)
    assert client.post(URL, json={**TBO, "slug": "other"}, headers=h).status_code == 409
    res = client.post(
        URL, json={"supplier_code": "TBO2", "supplier_name": "x", "slug": "tbo"}, headers=h
    )
    assert res.status_code == 409


def test_invalid_inputs(client, db):
    h = _h(client, db)
    bad_cap = {**TBO, "capabilities": [{"capability_code": "teleport"}]}
    assert client.post(URL, json=bad_cap, headers=h).status_code == 422
    dup_cap = {
        **TBO,
        "capabilities": [{"capability_code": "search"}, {"capability_code": "search"}],
    }
    assert client.post(URL, json=dup_cap, headers=h).status_code == 422
    bad_host = {**TBO, "allowed_hosts": [{"host": "https://evil.com/x"}]}
    res = client.post(URL, json=bad_host, headers=h)
    assert res.status_code == 422
    assert "host name only" in res.json()["error"]["message"]
    ip_host = {**TBO, "allowed_hosts": [{"host": "169.254.169.254"}]}
    assert client.post(URL, json=ip_host, headers=h).status_code == 422
    assert client.post(URL, json={**TBO, "slug": "Bad Slug"}, headers=h).status_code == 422


def test_update_replace_and_audit(client, db):
    h = _h(client, db)
    sid = client.post(URL, json=TBO, headers=h).json()["id"]

    res = client.patch(
        f"{URL}/{sid}", json={"supplier_name": "TBO", "status": "disabled"}, headers=h
    )
    assert res.json()["status"] == "disabled"

    res = client.put(f"{URL}/{sid}/capabilities", json=[{"capability_code": "search"}], headers=h)
    assert [c["capability_code"] for c in res.json()["capabilities"]] == ["search"]

    res = client.put(f"{URL}/{sid}/allowed-hosts", json=[{"host": "api.tbo.com"}], headers=h)
    assert [x["host"] for x in res.json()["allowed_hosts"]] == ["api.tbo.com"]

    # A failing replacement leaves existing hosts untouched.
    bad = client.put(f"{URL}/{sid}/allowed-hosts", json=[{"host": "10.0.0.1"}], headers=h)
    assert bad.status_code == 422
    assert [x["host"] for x in client.get(f"{URL}/{sid}").json()["allowed_hosts"]] == [
        "api.tbo.com"
    ]

    actions = [
        a.action
        for a in db.scalars(
            select(AuditLog).where(AuditLog.resource_type == "supplier").order_by(AuditLog.id)
        )
    ]
    assert actions == [
        "supplier.created",
        "supplier.updated",
        "supplier.capabilities_updated",
        "supplier.allowed_hosts_updated",
    ]


def test_list_and_search(client, db):
    h = _h(client, db)
    client.post(URL, json=TBO, headers=h)
    client.post(URL, json={"supplier_code": "HOTELBEDS", "supplier_name": "Hotelbeds"}, headers=h)
    assert client.get(URL).json()["total"] == 2
    assert client.get(URL, params={"search": "beds"}).json()["items"][0]["slug"] == "hotelbeds"


def test_permissions(client, db):
    h = _h(client, db, roles=["operator"])
    assert client.get(URL).status_code == 200
    assert client.post(URL, json=TBO, headers=h).status_code == 403


def test_list_includes_adapter_and_usage(client, db, acme_adapter):
    from .helpers import make_client, make_profile, make_supplier

    make_admin(db)
    login(client)
    acme = make_supplier(db, "ACME", hosts=["api.acme.test", "sandbox.acme.test"])
    make_supplier(db, "NOADAPTER")
    x, y = make_client(db, "XCLIENT"), make_client(db, "YCLIENT")
    make_profile(db, x, acme, "XP")
    make_profile(db, x, acme, "XPROD", environment="production")
    make_profile(db, y, acme, "YP")

    items = {s["supplier_code"]: s for s in client.get(URL).json()["items"]}
    a = items["ACME"]
    assert a["adapter_installed"] is True and a["adapter_name"]
    assert a["host_count"] == 2
    assert a["connection_count"] == 3 and a["client_count"] == 2
    n = items["NOADAPTER"]
    assert n["adapter_installed"] is False and n["adapter_name"] is None
    assert n["connection_count"] == 0 and n["client_count"] == 0
