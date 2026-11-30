"""DidaTravel credentials: two APIs, two accounts.

- Rate API (apiint.didatravel.com, availability): ClientID and LicenseKey travel in the
  "Header" of every request body; no token, no login call.
- Static content API (static-apiint.didatravel.com, content): HTTP Basic,
  "Authorization: Basic base64(<username>:<password>)". formatting_api keeps the
  encoded value as DIDA_API_KEY; raw_content_create encodes it from DIDA_USERNAME and
  DIDA_PASSWORD. cache-rate-supplier notes that DIDA_USERNAME / DIDA_PASSWORD belong to
  another Dida account than the ClientID / LicenseKey, so both pairs are stored.
"""

from __future__ import annotations

import base64
from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
CLIENT_ID = "client_id"
LICENSE_KEY = "license_key"
STATIC_USERNAME = "static_username"
STATIC_PASSWORD = "static_password"

HEADER_KEY = "Header"


def rate_header(secrets: Mapping[str, str]) -> dict[str, str]:
    return {"ClientID": secrets[CLIENT_ID].strip(), "LicenseKey": secrets[LICENSE_KEY].strip()}


def static_authorization(secrets: Mapping[str, str]) -> dict[str, str]:
    raw = f"{secrets[STATIC_USERNAME].strip()}:{secrets[STATIC_PASSWORD]}"
    return {"Authorization": "Basic " + base64.b64encode(raw.encode()).decode()}
