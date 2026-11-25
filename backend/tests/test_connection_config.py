import pytest
from sqlalchemy import select

from app.connection_manager.endpoint_loader import validate_path
from app.core.url_safety import UnsafeUrlError
from app.db.models.audit import AuditLog

from .helpers import login, make_admin, make_client, make_profile, make_supplier, set_credentials

pytestmark = pytest.mark.usefixtures("acme_adapter")


def _setup(client, db, *, base_url="https://api.acme.test/hotel"):
    make_admin(db)
    h = {"X-CSRF-Token": login(client)}
    supplier = make_supplier(
        db, "ACME", hosts=["api.acme.test", "*.acme-cdn.test"], ops=["availability", "search"]
    )
    profile = make_profile(db, make_client(db), supplier)
    if base_url:
        res = client.patch(
            f"/api/v1/admin/profiles/{profile.id}", json={"base_url": base_url}, headers=h
        )
        assert res.status_code == 200, res.text
    return h, profile, f"/api/v1/admin/profiles/{profile.id}"


def test_base_url_validated_against_allowed_hosts(client, db):
    h, _profile, url = _setup(client, db, base_url=None)
    for bad in [
        "https://evil.test",
        "http://api.acme.test",
        "https://api.acme.test?x=1",
        "https://u:p@api.acme.test",
    ]:
        res = client.patch(url, json={"base_url": bad}, headers=h)
        assert res.status_code == 422, bad
    ok = client.patch(url, json={"base_url": "https://API.acme.test/hotel/"}, headers=h)
    assert ok.json()["base_url"] == "https://api.acme.test/hotel"
    cleared = client.patch(url, json={"base_url": ""}, headers=h)
    assert cleared.json()["base_url"] is None


def test_effective_endpoints_from_adapter_defaults(client, db):
    _, _, url = _setup(client, db)
    body = client.get(f"{url}/endpoints").json()
    assert body["error"] is None
    eps = {e["endpoint_key"]: e for e in body["endpoints"]}
    assert eps["availability"]["url"] == "https://api.acme.test/hotel/v1/availability"
    assert eps["search"]["http_method"] == "GET"
    assert all(e["source"] == "adapter" for e in eps.values())


def test_endpoint_overrides(client, db):
    h, _, url = _setup(client, db)
    res = client.put(
        f"{url}/endpoints",
        json=[
            {
                "endpoint_key": "availability",
                "path": "/v2/avail",
                "extra_config": {"page_size": 50},
            },
            {
                "endpoint_key": "search",
                "base_url": "https://eu.acme-cdn.test",
                "http_method": "POST",
            },
        ],
        headers=h,
    )
    assert res.status_code == 200, res.text
    eps = {e["endpoint_key"]: e for e in res.json()["endpoints"]}
    assert eps["availability"]["url"] == "https://api.acme.test/hotel/v2/avail"
    assert eps["availability"]["extra_config"] == {"page_size": 50}
    assert eps["search"]["url"] == "https://eu.acme-cdn.test/v1/search"
    assert eps["search"]["http_method"] == "POST"
    assert eps["availability"]["source"] == eps["search"]["source"] == "override"
    assert eps["booking"]["source"] == "adapter"
    assert db.scalars(select(AuditLog).where(AuditLog.action == "endpoint.updated")).one()


@pytest.mark.parametrize(
    "item",
    [
        {"endpoint_key": "availability", "base_url": "https://evil.test"},
        {"endpoint_key": "availability", "path": "https://evil.test/x"},
        {"endpoint_key": "availability", "path": "//evil.test/x"},
        {"endpoint_key": "availability", "path": "/a/../../admin"},
        {"endpoint_key": "availability", "extra_config": {"password": "x"}},
        {"endpoint_key": "availability", "http_method": "TRACE"},
    ],
)
def test_endpoint_override_rejections(client, db, item):
    h, _, url = _setup(client, db)
    assert client.put(f"{url}/endpoints", json=[item], headers=h).status_code == 422


def test_auth_config_defaults_and_update(client, db):
    h, _, url = _setup(client, db)
    view = client.get(f"{url}/auth").json()
    assert view["configured"] is False
    assert view["auth_type"] == "basic"
    assert view["required_credentials"] == ["agency_code", "username", "password"]

    res = client.put(
        f"{url}/auth",
        json={
            "auth_type": "api_key",
            "auth_config": {"header_name": "X-Acme-Key", "agency_header": "X-Agency"},
        },
        headers=h,
    )
    assert res.status_code == 200, res.text
    assert res.json()["required_credentials"] == ["agency_code", "api_key"]
    assert res.json()["auth_config"] == {"header_name": "X-Acme-Key", "agency_header": "X-Agency"}


@pytest.mark.parametrize(
    "body",
    [
        {"auth_type": "bearer"},  # not supported by adapter
        {"auth_type": "api_key", "auth_config": {"unknown": "x"}},
        {"auth_type": "oauth2_client_credentials"},  # token endpoint missing
        {"auth_type": "oauth2_client_credentials", "token_endpoint": "https://evil.test/token"},
        {"auth_type": "basic", "token_endpoint": "https://api.acme.test/token"},
    ],
)
def test_auth_config_rejections(client, db, body):
    h, _, url = _setup(client, db)
    assert client.put(f"{url}/auth", json=body, headers=h).status_code == 422


def test_oauth2_token_endpoint_allowed(client, db):
    h, _, url = _setup(client, db)
    res = client.put(
        f"{url}/auth",
        json={
            "auth_type": "oauth2_client_credentials",
            "token_endpoint": "https://api.acme.test/oauth/token",
            "auth_config": {"scope": "hotels"},
        },
        headers=h,
    )
    assert res.status_code == 200, res.text
    assert res.json()["token_endpoint"] == "https://api.acme.test/oauth/token"


def test_readiness_report(client, db):
    _h, profile, url = _setup(client, db)
    report = client.get(f"{url}/readiness").json()
    assert report["ready"] is False
    assert report["missing_credentials"] == ["agency_code", "username", "password"]
    assert report["supported_operations"] == ["availability", "search"]

    set_credentials(db, profile, {"agency_code": "A1", "username": "u", "password": "p"})
    report = client.get(f"{url}/readiness").json()
    assert report["ready"] is True, report["problems"]

    creds = client.get(f"{url}/credentials").json()
    assert creds["required_keys"] == ["agency_code", "username", "password"]
    assert creds["missing_keys"] == []


def test_readiness_without_adapter(client, db):
    make_admin(db)
    login(client)
    profile = make_profile(db, make_client(db), make_supplier(db, "NOADAPTER"))
    report = client.get(f"/api/v1/admin/profiles/{profile.id}/readiness").json()
    assert report["adapter_available"] is False and report["ready"] is False


def test_validate_path():
    assert validate_path("/v1/hotels/{id}") == "/v1/hotels/{id}"
    for bad in ["http://x", "//x", "/a/../b", "/a?b=1", "/a\\b"]:
        with pytest.raises(UnsafeUrlError):
            validate_path(bad)
