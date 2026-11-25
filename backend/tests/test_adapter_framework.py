import base64

import httpx
import pytest

from app.core.errors import OblixError
from app.core.operations import SupplierOperation
from app.db.enums import CredentialType
from app.supplier_adapters import registry
from app.supplier_adapters.base.adapter import AdapterResult, SupplierAdapter, check_response
from app.supplier_adapters.base.auth import (
    ApiKeyAuth,
    BasicAuth,
    BearerAuth,
    OAuth2ClientCredentials,
    strategy_for,
)
from app.supplier_adapters.base.contract import (
    AdapterContract,
    AuthType,
    CredentialRequirement,
    OperationSpec,
)
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError

from .fakes import FakeHttp, connection
from .helpers import login, make_admin


def _req() -> httpx.Request:
    return httpx.Request("POST", "https://api.test.example/avail")


async def test_basic_auth():
    req = _req()
    await BasicAuth().apply(req, connection(secrets={"username": "u", "password": "p"}), FakeHttp())
    assert req.headers["Authorization"] == "Basic " + base64.b64encode(b"u:p").decode()


async def test_api_key_header_and_query():
    req = _req()
    conn = connection(secrets={"api_key": "K"}, auth_config={"header_name": "Api-Key"})
    await ApiKeyAuth().apply(req, conn, FakeHttp())
    assert req.headers["Api-Key"] == "K"

    req2 = _req()
    await ApiKeyAuth().apply(
        req2, connection(secrets={"api_key": "K"}, auth_config={"query_param": "key"}), FakeHttp()
    )
    assert req2.url.params["key"] == "K"


async def test_bearer_auth():
    req = _req()
    await BearerAuth().apply(req, connection(secrets={"token": "T"}), FakeHttp())
    assert req.headers["Authorization"] == "Bearer T"


async def test_oauth2_fetches_caches_and_refreshes_on_credential_change():
    strategy = OAuth2ClientCredentials()
    http = FakeHttp(
        [
            httpx.Response(200, json={"access_token": "AT1", "expires_in": 3600}),
            httpx.Response(200, json={"access_token": "AT2", "expires_in": 3600}),
        ]
    )
    cfg = {"token_endpoint": "https://api.test.example/oauth/token", "scope": "hotel"}
    conn = connection(secrets={"client_id": "id", "client_secret": "s1"}, auth_config=cfg)

    r1, r2 = _req(), _req()
    await strategy.apply(r1, conn, http)
    await strategy.apply(r2, conn, http)
    assert r1.headers["Authorization"] == r2.headers["Authorization"] == "Bearer AT1"
    assert len(http.calls) == 1
    call = http.calls[0]
    assert call["data"]["grant_type"] == "client_credentials" and call["data"]["scope"] == "hotel"
    assert call["authenticate"] is False

    changed = connection(secrets={"client_id": "id", "client_secret": "s2"}, auth_config=cfg)
    r3 = _req()
    await strategy.apply(r3, changed, http)
    assert r3.headers["Authorization"] == "Bearer AT2"


async def test_oauth2_failure_is_safe():
    strategy = OAuth2ClientCredentials()
    http = FakeHttp([httpx.Response(401, json={"error": "invalid_client", "secret": "leak"})])
    conn = connection(
        secrets={"client_id": "id", "client_secret": "s"},
        auth_config={"token_endpoint": "https://api.test.example/t"},
    )
    with pytest.raises(SupplierAuthError) as exc:
        await strategy.apply(_req(), conn, http)
    assert "leak" not in exc.value.message


def test_strategy_lookup():
    assert strategy_for("custom") is None
    assert isinstance(strategy_for("basic"), BasicAuth)


def test_contract_required_keys():
    contract = AdapterContract(
        slug="x",
        display_name="X",
        auth_types=(AuthType.BASIC, AuthType.API_KEY),
        credentials=(CredentialRequirement("agency_code", CredentialType.OTHER),),
    )
    assert contract.required_credential_keys("basic") == ("agency_code", "username", "password")
    assert contract.required_credential_keys(AuthType.API_KEY) == ("agency_code", "api_key")
    assert contract.default_auth_type is AuthType.BASIC


class _EchoAdapter(SupplierAdapter):
    contract = AdapterContract(
        slug="echo-test",
        display_name="Echo",
        auth_types=(AuthType.NONE,),
        operations={SupplierOperation.AVAILABILITY: OperationSpec("/avail")},
    )


async def test_execute_passthrough_and_unsupported():
    adapter = _EchoAdapter()
    http = FakeHttp([httpx.Response(200, json={"rooms": 3})])
    result = await adapter.execute(SupplierOperation.AVAILABILITY, connection(), {"hotel": 1}, http)
    assert isinstance(result, AdapterResult) and result.data == {"rooms": 3}
    assert http.calls[0]["json"] == {"hotel": 1} and http.calls[0]["idempotent"] is True

    with pytest.raises(OblixError) as exc:
        await adapter.execute(SupplierOperation.BOOKING, connection(), {}, http)
    assert exc.value.code == "OPERATION_NOT_SUPPORTED"


async def test_missing_endpoint_config():
    with pytest.raises(OblixError) as exc:
        await _EchoAdapter().execute(
            SupplierOperation.AVAILABILITY, connection(endpoints={"x": None}), {}, FakeHttp()
        )
    assert exc.value.code == "ENDPOINT_CONFIGURATION_ERROR"


@pytest.mark.parametrize(
    ("status", "error"),
    [
        (401, SupplierAuthError),
        (403, SupplierAuthError),
        (500, SupplierApiError),
        (422, SupplierApiError),
    ],
)
def test_check_response_mapping(status, error):
    with pytest.raises(error):
        check_response(httpx.Response(status, text="internal details password=x"))
    check_response(httpx.Response(200))


def test_registry_register_and_conflict():
    registry.register(_EchoAdapter)
    try:
        assert isinstance(registry.get_adapter("echo-test"), _EchoAdapter)
        assert registry.get_contract("echo-test").display_name == "Echo"

        class _Other(SupplierAdapter):
            contract = AdapterContract(
                slug="echo-test", display_name="Other", auth_types=(AuthType.NONE,)
            )

        with pytest.raises(RuntimeError):
            registry.register(_Other)
    finally:
        registry.unregister("echo-test")
    assert registry.get_adapter("echo-test") is None


def test_connection_repr_hides_secrets():
    conn = connection(secrets={"password": "hunter2"})
    assert "hunter2" not in repr(conn)
    assert "hunter2" not in str(conn.secrets)


def test_adapters_endpoint(client, db):
    registry.register(_EchoAdapter)
    try:
        make_admin(db)
        login(client)
        res = client.get("/api/v1/admin/adapters")
        assert res.status_code == 200
        echo = next(a for a in res.json() if a["slug"] == "echo-test")
        assert echo["operations"][0]["operation"] == "availability"
        assert echo["required_credentials_by_auth"] == {"none": []}
    finally:
        registry.unregister("echo-test")
