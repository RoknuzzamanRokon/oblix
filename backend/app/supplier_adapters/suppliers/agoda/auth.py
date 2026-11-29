"""Agoda affiliate credentials: one site ID and one API key, sent differently per API.

- Availability (Affiliate Lite API v4): header  Authorization: <site_id>:<api_key>
- Content feed (datafeeds getfeed):    query   site_id=<site_id>&apikey=<api_key>

Taken from the working integrations in cache-rate-supplier (rateUpdate/agoda_rate.py)
and formatting_api (fetch_agoda_raw); see docs/README.md.
"""

from __future__ import annotations

from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
SITE_ID = "site_id"
API_KEY = "api_key"


def authorization_header(secrets: Mapping[str, str]) -> dict[str, str]:
    return {"Authorization": f"{secrets[SITE_ID].strip()}:{secrets[API_KEY].strip()}"}


def feed_params(secrets: Mapping[str, str]) -> dict[str, str]:
    return {"site_id": secrets[SITE_ID].strip(), "apikey": secrets[API_KEY].strip()}
