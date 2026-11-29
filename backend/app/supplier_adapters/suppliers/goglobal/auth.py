"""GoGlobal credentials travel inside every request, in the <Header> of the XML request:

    <Header><Agency>..</Agency><User>..</User><Password>..</Password>
            <Operation>HOTEL_SEARCH_REQUEST</Operation><OperationType>Request</OperationType>
    </Header>

GoGlobal echoes Agency and User back in the answer's Header; `CREDENTIAL_FIELDS` lists
what OBLIX removes before the answer reaches a client.
"""

from __future__ import annotations

from collections.abc import Mapping
from xml.sax.saxutils import escape

# Credential keys stored per connection (dashboard > connection > Credentials).
AGENCY = "agency"
USERNAME = "username"
PASSWORD = "password"

CREDENTIAL_FIELDS = ("Agency", "User", "Password")


def header_xml(secrets: Mapping[str, str], operation: str) -> str:
    return (
        f"<Header><Agency>{escape(secrets[AGENCY].strip())}</Agency>"
        f"<User>{escape(secrets[USERNAME].strip())}</User>"
        f"<Password>{escape(secrets[PASSWORD])}</Password>"
        f"<Operation>{operation}</Operation><OperationType>Request</OperationType></Header>"
    )
