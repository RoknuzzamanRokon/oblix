"""Host and URL validation used for SSRF protection.

Rules:
- Supplier allowed hosts are hostnames (optionally "*.example.com"), never URLs.
- IP literals are rejected, except loopback in non-production (local mock suppliers).
- Supplier base URLs must be https (http only for loopback in non-production), must not
  carry credentials, and their host must match an allowed host of that supplier.
- At request time, the resolved IPs must not be private / link-local / reserved
  (checked by the HTTP executor).
"""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

_LABEL = r"(?!-)[a-z0-9-]{1,63}(?<!-)"
_HOSTNAME_RE = re.compile(rf"^(\*\.)?({_LABEL}\.)+{_LABEL}$")
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


class UnsafeUrlError(ValueError):
    """Raised with a message that is safe to show to administrators."""


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value)
    except ValueError:
        return False
    return True


def normalize_allowed_host(host: str, *, allow_loopback: bool) -> str:
    value = host.strip().lower().rstrip(".")
    if not value:
        raise UnsafeUrlError("Host is required.")
    if "://" in value or "/" in value or "@" in value or ":" in value.replace("::1", ""):
        raise UnsafeUrlError("Enter a host name only (no scheme, port, path or credentials).")
    if value in LOOPBACK_HOSTS:
        if allow_loopback:
            return value
        raise UnsafeUrlError("Loopback hosts are not allowed in production.")
    if _is_ip(value):
        raise UnsafeUrlError("IP addresses are not allowed; use the supplier's host name.")
    if len(value) > 253 or not _HOSTNAME_RE.match(value):
        raise UnsafeUrlError(f"Invalid host name: {host!r}.")
    return value


def host_matches(host: str, allowed: str) -> bool:
    host = host.lower().rstrip(".")
    if allowed.startswith("*."):
        suffix = allowed[1:]  # ".example.com"
        return host.endswith(suffix) and host != suffix[1:]
    return host == allowed


def validate_base_url(url: str, allowed_hosts: list[str], *, allow_loopback: bool) -> str:
    """Return a normalised base URL or raise UnsafeUrlError."""
    raw = url.strip()
    try:
        parts = urlsplit(raw)
        port = parts.port
    except ValueError as exc:
        raise UnsafeUrlError("Invalid URL.") from exc
    host = (parts.hostname or "").lower()
    if parts.scheme not in {"https", "http"} or not host:
        raise UnsafeUrlError("URL must start with https:// and include a host.")
    if parts.username or parts.password:
        raise UnsafeUrlError("URL must not contain credentials.")
    if parts.query or parts.fragment:
        raise UnsafeUrlError("Base URL must not contain a query string or fragment.")
    loopback = host in LOOPBACK_HOSTS
    if loopback and not allow_loopback:
        raise UnsafeUrlError("Loopback URLs are not allowed in production.")
    if parts.scheme == "http" and not loopback:
        raise UnsafeUrlError("Supplier URLs must use https.")
    if _is_ip(host) and not loopback:
        raise UnsafeUrlError("IP address URLs are not allowed; use the supplier's host name.")
    if not any(host_matches(host, a) for a in allowed_hosts):
        raise UnsafeUrlError(f"Host {host!r} is not in this supplier's allowed hosts.")
    netloc = host if port is None else f"{host}:{port}"
    if ":" in host:  # IPv6 loopback
        netloc = f"[{host}]" if port is None else f"[{host}]:{port}"
    path = parts.path.rstrip("/")
    return f"{parts.scheme}://{netloc}{path}"


def is_public_ip(value: str) -> bool:
    ip = ipaddress.ip_address(value)
    return ip.is_global and not ip.is_multicast
