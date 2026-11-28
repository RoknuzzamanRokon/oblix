import pytest
from sqlalchemy import select

from app.core.errors import OblixError
from app.db.models.audit import AuditLog
from app.db.models.profile import SupplierApiProfile
from app.repositories.profile_repository import ProfileRepository
from app.services.profile_service import CLIENT_USABLE, choose_profile

from .helpers import login, make_admin, make_client, make_supplier

URL = "/api/v1/admin/profiles"


def _setup(client, db, roles=None):
    make_admin(db, roles=roles)
    h = {"X-CSRF-Token": login(client)}
    x, y = make_client(db, "XCLIENT"), make_client(db, "YCLIENT")
    tbo = make_supplier(db, "TBO")
    return h, x, y, tbo


def _create(client, h, client_id, supplier_id, code, **extra):
    body = {
        "client_id": client_id,
        "supplier_id": supplier_id,
        "profile_code": code,
        "profile_name": f"{code} profile",
        "environment": "sandbox",
        **extra,
    }
    return client.post(URL, json=body, headers=h)


def test_create_first_profile_becomes_default(client, db):
    h, x, _, tbo = _setup(client, db)
    res = _create(client, h, x.id, tbo.id, "x-tbo-sandbox")
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["profile_code"] == "X-TBO-SANDBOX"
    assert body["is_default"] is True
    assert body["client_code"] == "XCLIENT" and body["supplier_slug"] == "tbo"

    second = _create(client, h, x.id, tbo.id, "x-tbo-backup", priority=200).json()
    assert second["is_default"] is False

    prod = _create(client, h, x.id, tbo.id, "x-tbo-prod", environment="production").json()
    assert prod["is_default"] is True  # separate environment, separate default


def test_profile_code_unique_per_client_only(client, db):
    h, x, y, tbo = _setup(client, db)
    assert _create(client, h, x.id, tbo.id, "TBO-MAIN").status_code == 201
    assert _create(client, h, x.id, tbo.id, "tbo-main").status_code == 409
    assert _create(client, h, y.id, tbo.id, "TBO-MAIN").status_code == 201


def test_set_default_moves_flag(client, db):
    h, x, _, tbo = _setup(client, db)
    a = _create(client, h, x.id, tbo.id, "PA").json()
    b = _create(client, h, x.id, tbo.id, "PB").json()
    res = client.post(f"{URL}/{b['id']}/set-default", headers=h)
    assert res.json()["is_default"] is True
    assert client.get(f"{URL}/{a['id']}").json()["is_default"] is False
    defaults = db.scalars(
        select(SupplierApiProfile).where(SupplierApiProfile.default_key.is_not(None))
    ).all()
    assert [p.id for p in defaults] == [b["id"]]

    # creating with is_default=true steals the flag as well
    c = _create(client, h, x.id, tbo.id, "PC", is_default=True).json()
    assert c["is_default"] is True
    assert client.get(f"{URL}/{b['id']}").json()["is_default"] is False


def test_disabled_profile_cannot_be_default(client, db):
    h, x, _, tbo = _setup(client, db)
    _create(client, h, x.id, tbo.id, "PA")
    b = _create(client, h, x.id, tbo.id, "PB", status="disabled").json()
    assert client.post(f"{URL}/{b['id']}/set-default", headers=h).status_code == 422


def test_update_and_audit(client, db):
    h, x, _, tbo = _setup(client, db)
    pid = _create(client, h, x.id, tbo.id, "PA").json()["id"]
    res = client.patch(f"{URL}/{pid}", json={"timeout_seconds": 45, "retry_limit": 0}, headers=h)
    assert res.json()["timeout_seconds"] == 45
    client.patch(f"{URL}/{pid}", json={"status": "disabled"}, headers=h)
    assert client.patch(f"{URL}/{pid}", json={"timeout_seconds": 999}, headers=h).status_code == 422
    assert client.patch(f"{URL}/{pid}", json={"priority": None}, headers=h).status_code == 422
    actions = [
        a.action
        for a in db.scalars(
            select(AuditLog).where(AuditLog.resource_type == "profile").order_by(AuditLog.id)
        )
    ]
    assert actions == ["profile.created", "profile.updated", "profile.status_changed"]


def test_list_filters(client, db):
    h, x, y, tbo = _setup(client, db)
    _create(client, h, x.id, tbo.id, "PA")
    _create(client, h, y.id, tbo.id, "PB", environment="production")
    assert client.get(URL, params={"client_id": x.id}).json()["total"] == 1
    assert (
        client.get(URL, params={"environment": "production"}).json()["items"][0]["client_code"]
        == "YCLIENT"
    )


def test_unknown_client_or_supplier(client, db):
    h, x, _, tbo = _setup(client, db)
    assert _create(client, h, 999, tbo.id, "PA").status_code == 422
    assert _create(client, h, x.id, 999, "A").status_code == 422


def test_operator_can_manage_profiles(client, db):
    h, x, _, tbo = _setup(client, db, roles=["operator"])
    assert _create(client, h, x.id, tbo.id, "PA").status_code == 201


def test_read_only_cannot_write(client, db):
    h, x, _, tbo = _setup(client, db, roles=["read_only"])
    assert client.get(URL).status_code == 200
    assert _create(client, h, x.id, tbo.id, "PA").status_code == 403


# --- selection / tenant isolation ------------------------------------------------


def _profile(
    db, client, supplier, code, *, env="sandbox", status="active", priority=100, default=False
):
    p = SupplierApiProfile(
        client_id=client.id,
        supplier_id=supplier.id,
        profile_code=code,
        profile_name=code,
        environment=env,
        status=status,
        priority=priority,
        default_key=f"{client.id}:{supplier.id}:{env}" if default else None,
    )
    db.add(p)
    db.commit()
    return p


def test_choose_profile_prefers_default_then_priority(db):
    x, tbo = make_client(db), make_supplier(db)
    low = _profile(db, x, tbo, "LOW", priority=10)
    dflt = _profile(db, x, tbo, "DEFAULT", priority=50, default=True)
    cands = ProfileRepository(db).candidates(
        client_id=x.id, supplier_id=tbo.id, environment="sandbox"
    )
    assert choose_profile(cands, allowed_statuses=CLIENT_USABLE).id == dflt.id

    dflt.status = "disabled"
    db.commit()
    assert choose_profile(cands, allowed_statuses=CLIENT_USABLE).id == low.id


def test_choose_profile_errors(db):
    x, tbo = make_client(db), make_supplier(db)
    with pytest.raises(OblixError) as none:
        choose_profile([], allowed_statuses=CLIENT_USABLE)
    assert none.value.code == "SUPPLIER_CONNECTION_NOT_CONFIGURED"
    testing = _profile(db, x, tbo, "T", status="testing")
    with pytest.raises(OblixError) as disabled:
        choose_profile([testing], allowed_statuses=CLIENT_USABLE)
    assert disabled.value.code == "SUPPLIER_CONNECTION_DISABLED"


def test_candidates_never_cross_clients_or_environments(db):
    x, y, tbo = make_client(db, "XCLIENT"), make_client(db, "YCLIENT"), make_supplier(db)
    _profile(db, x, tbo, "X-SANDBOX", default=True)
    y_profile = _profile(db, y, tbo, "Y-SANDBOX", default=True)
    _profile(db, x, tbo, "X-PROD", env="production", default=True)
    repo = ProfileRepository(db)
    x_cands = repo.candidates(client_id=x.id, supplier_id=tbo.id, environment="sandbox")
    assert [p.profile_code for p in x_cands] == ["X-SANDBOX"]
    y_cands = repo.candidates(client_id=y.id, supplier_id=tbo.id, environment="sandbox")
    assert choose_profile(y_cands, allowed_statuses=CLIENT_USABLE).id == y_profile.id


def test_list_includes_readiness_and_last_test(client, db, acme_adapter):
    from app.db.models.connection_test import ConnectionTestLog

    from .helpers import set_credentials

    admin = make_admin(db)
    login(client)
    x = make_client(db, "XCLIENT")
    acme = make_supplier(db, "ACME", hosts=["api.acme.test"])
    ready = _profile(db, x, acme, "READY", default=True)
    ready.base_url = "https://api.acme.test"
    db.commit()
    set_credentials(db, ready, {"agency_code": "A", "username": "u", "password": "p"})
    _profile(db, x, acme, "MISSING")
    _profile(db, x, make_supplier(db, "NOADAPTER"), "NOAD")
    db.add(
        ConnectionTestLog(profile_id=ready.id, tested_by=admin.id, status="success", latency_ms=120)
    )
    db.commit()

    items = {p["profile_code"]: p for p in client.get(URL).json()["items"]}
    assert items["READY"]["readiness"] == {"ready": True, "label": "Ready", "issues": 0}
    assert items["READY"]["last_test"]["latency_ms"] == 120
    assert items["MISSING"]["readiness"]["ready"] is False
    assert items["MISSING"]["readiness"]["label"].endswith("issues")
    assert items["MISSING"]["last_test"] is None
    assert items["NOAD"]["readiness"]["label"] == "No adapter"
