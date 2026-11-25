import httpx
import pytest
import respx
from sqlalchemy import select

from app.db.models.audit import AuditLog
from app.supplier_adapters.registry import load_builtin_adapters

from .helpers import login, make_admin, make_client, make_profile, make_supplier, set_credentials


@pytest.fixture(autouse=True)
def _mock_adapter():
    load_builtin_adapters(include_development=True)


def _setup(client, db, roles=None, status="active"):
    make_admin(db, roles=roles)
    h = {"X-CSRF-Token": login(client)}
    sup = make_supplier(db, "MOCK", hosts=["mock-supplier.test"], ops=["availability"])
    profile = make_profile(db, make_client(db), sup, status=status)
    profile.base_url = "https://mock-supplier.test"
    db.commit()
    set_credentials(db, profile, {"username": "x-user", "password": "x-pass", "agency_code": "XA"})
    return h, profile, f"/api/v1/admin/profiles/{profile.id}"


@respx.mock
def test_successful_test_is_logged(client, db):
    h, _profile, url = _setup(client, db)
    route = respx.get("https://mock-supplier.test/ping").mock(
        return_value=httpx.Response(200, json={"status": "ok"})
    )
    res = client.post(f"{url}/test", headers=h)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "success" and body["error_code"] is None
    assert body["latency_ms"] is not None
    assert route.calls.last.request.headers["x-agency-code"] == "XA"
    history = client.get(f"{url}/tests").json()
    assert history["total"] == 1 and history["items"][0]["status"] == "success"
    audit = db.scalars(select(AuditLog).where(AuditLog.action == "connection.tested")).one()
    assert audit.safe_metadata["status"] == "success"


@respx.mock
def test_failed_test_is_sanitized(client, db):
    h, _, url = _setup(client, db)
    respx.get("https://mock-supplier.test/ping").mock(
        return_value=httpx.Response(401, text="user x-user pw x-pass")
    )
    body = client.post(f"{url}/test", headers=h).json()
    assert body["status"] == "failed" and body["error_code"] == "SUPPLIER_AUTH_FAILED"
    assert "x-pass" not in str(body)


def test_testing_status_profile_can_be_tested(client, db):
    with respx.mock:
        respx.get("https://mock-supplier.test/ping").mock(return_value=httpx.Response(200))
        h, _, url = _setup(client, db, status="testing")
        assert client.post(f"{url}/test", headers=h).json()["status"] == "success"


def test_disabled_profile_reports_failure(client, db):
    h, _, url = _setup(client, db, status="disabled")
    body = client.post(f"{url}/test", headers=h).json()
    assert body["status"] == "failed" and body["error_code"] == "SUPPLIER_CONNECTION_DISABLED"


def test_missing_credentials_reported(client, db):
    make_admin(db)
    h = {"X-CSRF-Token": login(client)}
    sup = make_supplier(db, "MOCK", hosts=["mock-supplier.test"])
    profile = make_profile(db, make_client(db), sup)
    profile.base_url = "https://mock-supplier.test"
    db.commit()
    body = client.post(f"/api/v1/admin/profiles/{profile.id}/test", headers=h).json()
    assert body["error_code"] == "CREDENTIAL_CONFIGURATION_ERROR"


def test_permission_required(client, db):
    h, _, url = _setup(client, db, roles=["read_only"])
    assert client.post(f"{url}/test", headers=h).status_code == 403
    assert client.get(f"{url}/tests").status_code == 200
