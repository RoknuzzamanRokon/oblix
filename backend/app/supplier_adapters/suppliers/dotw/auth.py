"""DOTW (WebBeds, DOTWconnect V4) credentials travel inside every request:

    <customer><username>..</username><password>MD5</password><id>company code</id>
              <source>1</source><product>hotel</product><request command="..">..</request>
    </customer>

There is no token and no login call; OBLIX builds <customer> around the client's
<request>. The password is sent as the lowercase hex MD5 of the plain password. A
stored value that already is 32 hex characters is sent as it is, as formatting_api does
(an older .env kept the hash).
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
USERNAME = "username"
PASSWORD = "password"
COMPANY_CODE = "company_code"

_MD5_HEX = re.compile(r"[0-9a-fA-F]{32}")


def password_md5(password: str) -> str:
    if _MD5_HEX.fullmatch(password):
        return password.lower()
    return hashlib.md5(password.encode("utf-8")).hexdigest()  # noqa: S324 (DOTW's scheme)


def customer_login(secrets: Mapping[str, str]) -> dict[str, str]:
    """The first <customer> children, in DOTW's order, in xmltodict's shape."""
    return {
        "username": secrets[USERNAME].strip(),
        "password": password_md5(secrets[PASSWORD]),
        "id": secrets[COMPANY_CODE].strip(),
        "source": "1",
        "product": "hotel",
    }
