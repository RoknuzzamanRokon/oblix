"""Hotelbeds request signing.

DRAFT, from public Hotelbeds material; confirm against docs/README.md. Every call carries:
- Api-key:     the API key
- X-Signature: hex SHA-256 of api_key + secret + current Unix time in seconds
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
API_KEY = "api_key"
SECRET = "secret"


def signature_headers(secrets: Mapping[str, str], *, now: float | None = None) -> dict[str, str]:
    api_key = secrets[API_KEY]
    timestamp = int(time.time() if now is None else now)
    signature = hashlib.sha256(f"{api_key}{secrets[SECRET]}{timestamp}".encode()).hexdigest()
    return {"Api-key": api_key, "X-Signature": signature}
