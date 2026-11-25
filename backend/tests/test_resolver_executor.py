import base64

import httpx
import pytest
import respx

from app.connection_manager import http_client as http_client_module
from app.connection_manager.executor import execute
from app.connection_manager.http_client import SupplierHttpClient
from app.connection_manager.resolver import ConnectionResolver
from app.core.config import get_settings
from app.core.errors import OblixError
from app.core.operations import SupplierOperation
from app.db.models.supplier import SupplierCapability
from app.services.client_auth_service import authenticate_client

from .fakes import connection
from .helpers import bearer, make_client, make_profile, make_supplier, make_token, set_credentials

pytestmark = pytest.mark.usefixtures("acme_adapter")
AVAIL = SupplierOperation.AVAILABILITY


def _world(db):
    acme = make_supplier(
        db, "ACME", hosts=["api.acme.test", "eu.acme.test"], ops=["availability", "search"]
    )
    x, y = make_client(db, "XCLIENT"), make_client(db, "YCLIENT")
    px = make_profile(db, x, acme, "X-MAIN")
    py = make_profile(db, y, acme, "Y-MAIN")
    px.base_url = "https://api.acme.test"
    py.base_url = "https://eu.acme.test"
    db.commit()
    set_credentials(db, px, {"agency_code": "XA", "username": "x-user", "password": "x-pass"})
    set_credentials(db, py, {"agency_code": "YA", "username": "y-user", "password": "y-pass"})
    return acme, x, y, px, py


def _ctx(db, client, **kw):
    return authenticate_client(db, bearer(make_token(db, client, **kw))["Authorization"])


def test_resolves_each_clients_own_profile(db):
    _, x, y, px, py = _world(db)
    rx = ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    ry = ConnectionResolver(db).resolve_for_client(_ctx(db, y), "ACME", AVAIL)
    assert rx.profile.id == px.id and ry.profile.id == py.id
    assert dict(rx.connection.secrets) == {
        "agency_code": "XA",
        "username": "x-user",
        "password": "x-pass",
    }
    assert ry.connection.secrets["username"] == "y-user"
    assert rx.connection.endpoints["availability"].url == "https://api.acme.test/v1/availability"
    assert ry.connection.endpoints["availability"].url == "https://eu.acme.test/v1/availability"


def test_environment_from_token(db):
    _, x, _, _, _ = _world(db)
    with pytest.raises(OblixError) as exc:
        ConnectionResolver(db).resolve_for_client(
            _ctx(db, x, environment="production"), "acme", AVAIL
        )
    assert exc.value.code == "SUPPLIER_CONNECTION_NOT_CONFIGURED"


def test_resolution_errors(db):
    acme, x, _, px, _ = _world(db)
    r = ConnectionResolver(db)
    with pytest.raises(OblixError) as e1:
        r.resolve_for_client(_ctx(db, x), "nope", AVAIL)
    assert e1.value.code == "SUPPLIER_NOT_FOUND"

    with pytest.raises(OblixError) as e2:
        r.resolve_for_client(_ctx(db, x, scopes=["ops:search"]), "acme", AVAIL)
    assert e2.value.code == "INSUFFICIENT_SCOPE"

    with pytest.raises(OblixError) as e3:
        r.resolve_for_client(_ctx(db, x, scopes=["ops:booking"]), "acme", SupplierOperation.BOOKING)
    assert e3.value.code == "OPERATION_NOT_SUPPORTED"  # adapter yes, supplier capability no

    px.status = "disabled"
    db.commit()
    with pytest.raises(OblixError) as e4:
        r.resolve_for_client(_ctx(db, x), "acme", AVAIL)
    assert e4.value.code == "SUPPLIER_CONNECTION_DISABLED"

    acme.status = "disabled"
    db.commit()
    with pytest.raises(OblixError) as e5:
        r.resolve_for_client(_ctx(db, x), "acme", AVAIL)
    assert e5.value.code == "SUPPLIER_DISABLED"


def test_missing_credentials(db):
    acme = make_supplier(db, "ACME", hosts=["api.acme.test"])
    x = make_client(db)
    p = make_profile(db, x, acme)
    p.base_url = "https://api.acme.test"
    db.commit()
    set_credentials(db, p, {"username": "u"})
    with pytest.raises(OblixError) as exc:
        ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    assert exc.value.code == "CREDENTIAL_CONFIGURATION_ERROR"


def test_capability_toggle_respected(db):
    acme, x, _, _, _ = _world(db)
    for cap in acme.capabilities:
        if cap.capability_code == "availability":
            cap.is_supported = False
    db.add(SupplierCapability(supplier_id=acme.id, capability_code="content", is_supported=True))
    db.commit()
    with pytest.raises(OblixError) as exc:
        ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    assert exc.value.code == "OPERATION_NOT_SUPPORTED"


@respx.mock
async def test_execute_uses_profile_url_and_credentials(db):
    _, x, _, _, _ = _world(db)
    route = respx.post("https://api.acme.test/v1/availability").mock(
        return_value=httpx.Response(200, json={"hotels": [1, 2]})
    )
    res = ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    out = await execute(res, AVAIL, {"hotel_id": ["H1"]})
    assert out.result.data == {"hotels": [1, 2]}
    sent = route.calls.last.request
    assert sent.headers["Authorization"] == "Basic " + base64.b64encode(b"x-user:x-pass").decode()
    assert b"H1" in sent.content


@respx.mock
async def test_retry_only_idempotent(db):
    _, x, _, px, _ = _world(db)
    px.retry_limit = 2
    db.commit()
    route = respx.post("https://api.acme.test/v1/availability").mock(
        side_effect=[httpx.Response(503), httpx.Response(503), httpx.Response(200, json={"ok": 1})]
    )
    res = ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    out = await execute(res, AVAIL, {})
    assert out.attempts == 3 and route.call_count == 3

    conn = connection(auth_type="none")
    object.__setattr__(conn, "retry_limit", 3)
    booking = respx.post("https://api.test.example/book").mock(return_value=httpx.Response(503))
    async with SupplierHttpClient(conn, None) as http:
        resp = await http.request(
            "POST", "https://api.test.example/book", json={}, idempotent=False
        )
    assert resp.status_code == 503 and booking.call_count == 1


@respx.mock
async def test_timeout_and_connect_errors_are_sanitized(db):
    _, x, _, px, _ = _world(db)
    px.retry_limit = 0
    db.commit()
    respx.post("https://api.acme.test/v1/availability").mock(side_effect=httpx.ReadTimeout("slow"))
    res = ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    with pytest.raises(OblixError) as exc:
        await execute(res, AVAIL, {})
    assert exc.value.code == "SUPPLIER_TIMEOUT"

    respx.post("https://api.acme.test/v1/availability").mock(
        side_effect=httpx.ConnectError("refused 10.0.0.1")
    )
    with pytest.raises(OblixError) as exc2:
        await execute(res, AVAIL, {})
    assert exc2.value.code == "SUPPLIER_API_ERROR" and "10.0.0.1" not in exc2.value.message


@respx.mock
async def test_supplier_error_body_not_leaked(db):
    _, x, _, _, _ = _world(db)
    respx.post("https://api.acme.test/v1/availability").mock(
        return_value=httpx.Response(500, text="Traceback ... password=x-pass")
    )
    res = ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    with pytest.raises(OblixError) as exc:
        await execute(res, AVAIL, {})
    assert exc.value.code == "SUPPLIER_API_ERROR"
    assert "x-pass" not in exc.value.message and exc.value.details == {"supplier_status": 500}


@respx.mock
async def test_redirect_not_followed(db):
    _, x, _, _, _ = _world(db)
    respx.post("https://api.acme.test/v1/availability").mock(
        return_value=httpx.Response(302, headers={"Location": "http://169.254.169.254/"})
    )
    res = ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    with pytest.raises(OblixError):
        await execute(res, AVAIL, {})
    assert respx.calls.call_count == 1


async def test_destination_policy():
    conn = connection()
    async with SupplierHttpClient(conn, None) as http:
        for url in ["https://evil.test/x", "http://api.test.example/x", "https://169.254.169.254/"]:
            with pytest.raises(OblixError) as exc:
                await http.request("GET", url)
            assert "not allowed" in exc.value.message


async def test_dns_check_blocks_private_addresses(monkeypatch):
    monkeypatch.setattr(get_settings(), "ssrf_dns_check", True)

    async def fake_resolve(host, port):
        return ["10.1.2.3"]

    monkeypatch.setattr(http_client_module, "_resolve_ips", fake_resolve)
    async with SupplierHttpClient(connection(), None) as http:
        with pytest.raises(OblixError, match="not allowed"):
            await http.request("GET", "https://api.test.example/x")


@respx.mock
async def test_dns_check_allows_public_addresses(monkeypatch):
    monkeypatch.setattr(get_settings(), "ssrf_dns_check", True)

    async def fake_resolve(host, port):
        return ["93.184.216.34"]

    monkeypatch.setattr(http_client_module, "_resolve_ips", fake_resolve)
    respx.get("https://api.test.example/x").mock(return_value=httpx.Response(200))
    async with SupplierHttpClient(connection(), None) as http:
        assert (await http.request("GET", "https://api.test.example/x")).status_code == 200


@respx.mock
async def test_logs_contain_no_secrets_or_query(db, capsys):
    from app.core.logging import configure_logging

    configure_logging("INFO", json_output=True)
    _, x, _, _, _ = _world(db)
    respx.post("https://api.acme.test/v1/availability").mock(
        return_value=httpx.Response(200, json={})
    )
    res = ConnectionResolver(db).resolve_for_client(_ctx(db, x), "acme", AVAIL)
    await execute(res, AVAIL, {"secret_note": "dont-log-me"})
    out = capsys.readouterr().out
    assert "x-pass" not in out and "dont-log-me" not in out
    assert "/v1/availability" in out
