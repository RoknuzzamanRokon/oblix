"""eLong request signing, as raw_content_create's eLong scripts do it and eLong's
"interface common protocol" describes. Every call is the same GET, signed on its own
(there is no token):

    GET {base}/rest?user=..&method=..&timestamp=..&format=json&data=..&signature=..

    signature = md5(timestamp + md5(data + appkey) + secret), lower-case hex

timestamp is the Unix time in seconds, data the JSON string sent in the `data`
parameter, before URL encoding. Only `user` travels in the URL: the app key and the
secret are inside the signature.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
USER = "user"
APP_KEY = "appkey"
SECRET = "secret"


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()  # noqa: S324 (eLong's scheme)


def signature(data: str, timestamp: str, app_key: str, secret: str) -> str:
    return _md5(timestamp + _md5(data + app_key) + secret)


def signed_params(
    secrets: Mapping[str, str], method: str, data: str, *, now: float | None = None
) -> dict[str, str]:
    """The query string of one call to `method` with `data`."""
    timestamp = str(int(time.time() if now is None else now))
    return {
        "user": secrets[USER].strip(),
        "method": method,
        "timestamp": timestamp,
        "format": "json",
        "data": data,
        "signature": signature(data, timestamp, secrets[APP_KEY].strip(), secrets[SECRET].strip()),
    }
