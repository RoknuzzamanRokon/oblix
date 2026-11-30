"""Roibos (Juniper web service) credentials travel inside every request:

    <HotelAvailRQ ...><Login Password=".." Email=".."/>...</HotelAvailRQ>

There is no token and no login call; OBLIX adds <Login> to the client's request. A
wrong login answers HTTP 200 with <Error Code="INVALID_USER_OR_PASSWORD"
Text=" Login fails - Invalid user or password"/>.
"""

from __future__ import annotations

from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
EMAIL = "email"
PASSWORD = "password"

LOGIN_KEY = "Login"
WRONG_LOGIN = "INVALID_USER_OR_PASSWORD"


def login(secrets: Mapping[str, str]) -> dict[str, str]:
    """<Login> in xmltodict's shape: both values are attributes."""
    return {"@Password": secrets[PASSWORD], "@Email": secrets[EMAIL].strip()}
