"""EAN (Expedia Rapid) request signing, as cache-rate-supplier and formatting_api do it:

    Authorization: EAN APIKey=<api_key>,Signature=<sig>,timestamp=<ts>

where <ts> is the Unix time in seconds and <sig> the hex SHA-512 of api_key + secret + ts.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
API_KEY = "api_key"
SECRET = "secret"


def authorization_header(secrets: Mapping[str, str], *, now: float | None = None) -> dict[str, str]:
    api_key = secrets[API_KEY].strip()
    timestamp = str(int(time.time() if now is None else now))
    signature = hashlib.sha512(
        f"{api_key}{secrets[SECRET].strip()}{timestamp}".encode()
    ).hexdigest()
    return {"Authorization": f"EAN APIKey={api_key},Signature={signature},timestamp={timestamp}"}
