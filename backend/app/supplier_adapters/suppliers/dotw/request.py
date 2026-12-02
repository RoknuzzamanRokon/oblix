"""How DOTW operations call DOTWconnect V4, and how its errors become OBLIX errors.

Every call is a POST of plain XML (no SOAP) to the gateway:

    <customer><username/><password/><id/><source>1</source><product>hotel</product>
              [<language>en</language>]<request command="searchhotels">...</request>
    </customer>

**The client sends <request> (and optionally <language>) as JSON in xmltodict's shape**:
attributes are "@name" keys, repeated elements are lists, namespaced names keep their
prefix ("c:condition", "@xmlns:a"). OBLIX builds <customer> with the credentials around
it and sets the command: a client cannot send another command (a booking). Names are
checked and every value is escaped (dict_to_xml).

The answer is DOTW's XML as JSON in the same shape: {"result": {...}}. OBLIX removes
from it what DOTW echoes about the caller: the root's "@ip" (OBLIX's server address) and
every <postXml> (the request as sent, with the username and company code).

DOTW answers HTTP 200 for its own errors: <successful>FALSE</successful> and <error>
<code>..</code><details>..</details></error>.

- 8 / 20 (wrong username, password or company code), 25 (inactive customer):
  authentication failed.
- 31 (request from an IP address DOTW has not whitelisted): authentication failed, saying
  the OBLIX server's IPv4 address must be whitelisted.
- 900 / 901 (searches per second / per minute exceeded): rate limit.
- Any other code goes back to the client as it is (3 / 12 no rooms found, 107 past
  date, 0 unreadable request).

DOTW asks for gzip ("Accept-Encoding: gzip is mandatory", cache-rate-supplier).
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import (
    RATE_LIMIT_STATUS,
    SupplierApiError,
    SupplierAuthError,
)
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.base.xml_body import dict_to_xml, parse_xml_body
from app.supplier_adapters.suppliers.dotw.auth import customer_login

COMMAND = "searchhotels"
CLIENT_KEYS = ("language", "request")
WRONG_LOGIN = {"8", "20", "25"}
IP_REFUSED = "31"
RATE_LIMITED = {"900", "901"}
HEADERS = {"Content-Type": "text/xml", "Accept": "text/xml", "Accept-Encoding": "gzip"}


def _invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def build_body(connection: ResolvedConnection, payload: dict[str, Any]) -> bytes:
    request = payload.get("request")
    unknown = sorted(set(payload) - set(CLIENT_KEYS))
    if unknown or not isinstance(request, dict):
        raise _invalid(
            'Send DOTW\'s <request> element as JSON: {"request": {...}} (and optionally '
            '"language"). OBLIX adds the customer login.'
        )
    command = request.get("@command", COMMAND)
    if command != COMMAND:
        raise _invalid(f"Only the {COMMAND} command can be sent through OBLIX.")
    customer: dict[str, Any] = dict(customer_login(connection.secrets))
    if "language" in payload:
        customer["language"] = payload["language"]
    customer["request"] = {**request, "@command": COMMAND}
    return dict_to_xml({"customer": customer}).encode()


def _without_echoes(value: Any) -> Any:
    """A copy without <postXml> anywhere (DOTW's echo of the request)."""
    if isinstance(value, dict):
        return {k: _without_echoes(v) for k, v in value.items() if k != "postXml"}
    if isinstance(value, list):
        return [_without_echoes(item) for item in value]
    return value


def error_of(result: Any) -> tuple[str, str] | None:
    """(code, details) of DOTW's <error>, in <request> or at the root; None without."""
    if not isinstance(result, dict):
        return None
    request = result.get("request")
    error = request.get("error") if isinstance(request, dict) else None
    error = error if isinstance(error, dict) else result.get("error")
    if not isinstance(error, dict):
        return None
    return str(error.get("code") or "").strip(), str(error.get("details") or "").strip()


async def call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    payload: dict[str, Any],
) -> AdapterResult:
    response = await http.request(
        "POST", url, headers=HEADERS, content=build_body(connection, payload), idempotent=True
    )
    if response.status_code == 429:
        raise SupplierApiError("DOTW rate limit exceeded.", supplier_status=429)
    check_response(response)
    data = parse_xml_body(response)
    result = data.get("result")
    if not isinstance(result, dict):
        raise SupplierApiError("DOTW answered without <result>.", supplier_status=200)
    result = _without_echoes({k: v for k, v in result.items() if k != "@ip"})
    error = error_of(result)
    if error is not None:
        code, details = error
        if code in WRONG_LOGIN:
            raise SupplierAuthError(
                f"DOTW rejected the username, password or company code (error {code}).",
                supplier_code=code,
            )
        if code == IP_REFUSED:
            raise SupplierAuthError(
                "DOTW refused this server's IP address (error 31): DOTW must whitelist the "
                "OBLIX server's IPv4 address.",
                supplier_code=code,
            )
        if code in RATE_LIMITED:
            raise SupplierApiError(
                f"DOTW search limit exceeded (error {code}: {details}).",
                supplier_status=RATE_LIMIT_STATUS,
                supplier_code=code,
                supplier_message=details,
            )
    return AdapterResult(data={"result": result}, supplier_status=response.status_code)
