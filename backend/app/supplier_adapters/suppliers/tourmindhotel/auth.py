"""Tourmind credentials travel in the request body, in a RequestHeader object, plus two
non-secret HTTP headers (TMS API 2.0 documentation, "Authorization"):

    {"RequestHeader": {"AgentCode": ..., "UserName": ..., "Password": ...,
                       "RequestTime": "2026-11-29T10:00:00.000Z", "TransactionID": "<uuid>"}}
    X-Agent-Code: <agent code>
    X-Username:   <user name>
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import UTC, datetime

# Credential keys stored per connection (dashboard > connection > Credentials).
AGENT_CODE = "agent_code"
USERNAME = "username"
PASSWORD = "password"


def request_header(secrets: Mapping[str, str], *, now: datetime | None = None) -> dict[str, str]:
    moment = now or datetime.now(UTC)
    return {
        "AgentCode": secrets[AGENT_CODE].strip(),
        "UserName": secrets[USERNAME].strip(),
        "Password": secrets[PASSWORD],
        "RequestTime": moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z",
        "TransactionID": str(uuid.uuid4()),
    }


def http_headers(secrets: Mapping[str, str]) -> dict[str, str]:
    return {"X-Agent-Code": secrets[AGENT_CODE].strip(), "X-Username": secrets[USERNAME].strip()}
