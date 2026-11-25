def test_health_ok(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["app"] == "OBLIX"
    assert body["environment"] == "test"


def test_request_id_header_is_returned(client):
    res = client.get("/api/v1/health")
    assert len(res.headers["x-request-id"]) >= 8


def test_safe_incoming_request_id_is_kept(client):
    res = client.get("/api/v1/health", headers={"X-Request-ID": "abc12345-trace"})
    assert res.headers["x-request-id"] == "abc12345-trace"


def test_unsafe_incoming_request_id_is_replaced(client):
    res = client.get("/api/v1/health", headers={"X-Request-ID": "bad id <script>"})
    assert res.headers["x-request-id"] != "bad id <script>"
