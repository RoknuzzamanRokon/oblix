"""MG Holiday credentials travel inside every request body:

    {"Login": {"AgencyCode": "..", "Username": "..", "Password": ".."}, ...}

There is no token and no login call; OBLIX adds "Login" to the client's body.
"""

from __future__ import annotations

from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
AGENCY_CODE = "agency_code"
USERNAME = "username"
PASSWORD = "password"

LOGIN_KEY = "Login"


def login(secrets: Mapping[str, str]) -> dict[str, str]:
    return {
        "AgencyCode": secrets[AGENCY_CODE].strip(),
        "Username": secrets[USERNAME].strip(),
        "Password": secrets[PASSWORD],
    }
