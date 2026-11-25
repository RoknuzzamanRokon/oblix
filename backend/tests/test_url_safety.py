import pytest

from app.core.url_safety import (
    UnsafeUrlError,
    host_matches,
    is_public_ip,
    normalize_allowed_host,
    validate_base_url,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("API.TBO.com", "api.tbo.com"),
        ("*.tbo.com", "*.tbo.com"),
        ("sandbox.tbo.com.", "sandbox.tbo.com"),
    ],
)
def test_normalize_allowed_host_ok(raw, expected):
    assert normalize_allowed_host(raw, allow_loopback=False) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "https://api.tbo.com",
        "api.tbo.com/path",
        "api.tbo.com:443",
        "10.0.0.5",
        "user@host.com",
        "",
        "bad_host.com",
        "localhost",
    ],
)
def test_normalize_allowed_host_rejects(raw):
    with pytest.raises(UnsafeUrlError):
        normalize_allowed_host(raw, allow_loopback=False)


def test_loopback_only_when_allowed():
    assert normalize_allowed_host("localhost", allow_loopback=True) == "localhost"


def test_wildcard_matching():
    assert host_matches("api.tbo.com", "*.tbo.com")
    assert host_matches("a.b.tbo.com", "*.tbo.com")
    assert not host_matches("tbo.com", "*.tbo.com")
    assert not host_matches("eviltbo.com", "*.tbo.com")
    assert not host_matches("api.tbo.com.evil.io", "*.tbo.com")


def test_validate_base_url_ok():
    assert (
        validate_base_url("https://api.tbo.com/v2/", ["api.tbo.com"], allow_loopback=False)
        == "https://api.tbo.com/v2"
    )
    assert (
        validate_base_url("http://127.0.0.1:9000", ["127.0.0.1"], allow_loopback=True)
        == "http://127.0.0.1:9000"
    )


@pytest.mark.parametrize(
    "url",
    [
        "http://api.tbo.com",  # not https
        "https://evil.com",  # not allowed
        "https://user:pw@api.tbo.com",  # credentials
        "https://api.tbo.com?x=1",  # query
        "ftp://api.tbo.com",
        "https://169.254.169.254",  # metadata IP
        "http://127.0.0.1:9000",  # loopback in production
        "https://api.tbo.com:99999",  # bad port
    ],
)
def test_validate_base_url_rejects(url):
    with pytest.raises(UnsafeUrlError):
        validate_base_url(url, ["api.tbo.com", "127.0.0.1"], allow_loopback=False)


def test_is_public_ip():
    assert is_public_ip("8.8.8.8")
    for ip in [
        "10.1.2.3",
        "192.168.1.1",
        "127.0.0.1",
        "169.254.169.254",
        "::1",
        "fc00::1",
        "100.64.0.1",
    ]:
        assert not is_public_ip(ip), ip
