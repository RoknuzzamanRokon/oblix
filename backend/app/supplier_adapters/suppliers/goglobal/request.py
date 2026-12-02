"""How GoGlobal operations call the supplier.

Every call is a SOAP 1.2 MakeRequest. Its <xmlRequest> holds
<Root><Header>credentials</Header><Main>the search or info request</Main></Root>.
The client sends only <Main>, as JSON in xmltodict's shape:

    {"Main": {"@Version": "2.4", "Nationality": "ES", "Hotels": {"HotelId": [1, 2]}, ...}}

OBLIX adds the Header, wraps it in SOAP, and unwraps the answer: <MakeRequestResult>
holds JSON (searches asked with ResponseFormat="JSON") or XML, which OBLIX turns into
JSON in xmltodict's shape. Agency, User and Password are removed from the answer's
Header.

GoGlobal reports errors with HTTP 200, in Main/Error. 104 (bad credentials) and 219
(search rate limit, reported as supplier_status 429, retryable) become OBLIX errors; any
other code goes back to the client as it is, because it is about the client's request
(144 too many hotels, 220 too many cities).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import (
    RATE_LIMIT_STATUS,
    SupplierApiError,
    SupplierAuthError,
)
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.base.xml_body import dict_to_xml, parse_xml_body, xml_to_dict
from app.supplier_adapters.suppliers.goglobal.auth import CREDENTIAL_FIELDS, header_xml

SOAP_ENVELOPE = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<soap12:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
    'xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
    'xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
    '<soap12:Body><MakeRequest xmlns="http://www.goglobal.travel/">'
    "<requestType>{request_type}</requestType>"
    "<xmlRequest><![CDATA[{xml_request}]]></xmlRequest>"
    "</MakeRequest></soap12:Body></soap12:Envelope>"
)


@dataclass(frozen=True)
class GoGlobalOperation:
    name: str  # Header/Operation and the API-Operation HTTP header
    request_type: int  # MakeRequest/requestType
    defaults: dict[str, Any] = field(default_factory=dict)  # Main attributes if not sent


def _invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def _main(payload: dict[str, Any]) -> dict[str, Any]:
    main = payload.get("Main")
    if set(payload) != {"Main"} or not isinstance(main, dict):
        raise _invalid(
            'Send the GoGlobal <Main> element as JSON: {"Main": {...}}. '
            "OBLIX adds the Header with the credentials."
        )
    return main


def build_envelope(
    connection: ResolvedConnection, operation: GoGlobalOperation, payload: dict[str, Any]
) -> bytes:
    main = {**operation.defaults, **_main(payload)}
    inner = (
        "<Root>"
        + header_xml(connection.secrets, operation.name)
        + dict_to_xml({"Main": main})
        + "</Root>"
    )
    # Every value is escaped, so "]]>" cannot occur; refuse it anyway rather than break
    # out of the CDATA section.
    if "]]>" in inner:
        raise _invalid("The request contains ']]>', which cannot be sent.")
    return SOAP_ENVELOPE.format(request_type=operation.request_type, xml_request=inner).encode()


def _find(data: Any, local_name: str) -> Any:
    """The value of the first key whose name, without namespace prefix, is local_name."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key.rsplit(":", 1)[-1] == local_name:
                return value
            found = _find(value, local_name)
            if found is not None:
                return found
    return None


def _result(response: httpx.Response) -> Any:
    text = _find(parse_xml_body(response), "MakeRequestResult")
    if isinstance(text, dict):
        text = text.get("#text")
    text = text.strip() if isinstance(text, str) else ""
    if text.startswith("{"):
        try:
            return json.loads(text)
        except ValueError as exc:
            raise SupplierApiError("GoGlobal returned invalid JSON.") from exc
    if text.startswith("<"):
        return xml_to_dict(text.encode())
    raise SupplierApiError("GoGlobal returned an answer without a result.")


def _error(data: Any) -> tuple[str, str]:
    """(code, text) of Main/Error in a JSON answer ({"Code": .., "Message": ..}) or an
    XML one ({"@code": .., "#text": ..}); empty strings without an error."""
    if not isinstance(data, dict):
        return "", ""
    root = data.get("Root")
    main = (root if isinstance(root, dict) else data).get("Main")
    error = main.get("Error") if isinstance(main, dict) else None
    if isinstance(error, dict):
        code = error.get("Code", error.get("@code"))
        text = error.get("Message", error.get("#text"))
        return (str(code) if code is not None else ""), (str(text) if text is not None else "")
    return "", ""


def _without_credentials(data: Any) -> Any:
    if isinstance(data, dict):
        header = data.get("Header")
        if isinstance(header, dict):
            data["Header"] = {k: v for k, v in header.items() if k not in CREDENTIAL_FIELDS}
        root = data.get("Root")
        if isinstance(root, dict):
            _without_credentials(root)
    return data


async def call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    operation: GoGlobalOperation,
    payload: dict[str, Any],
) -> AdapterResult:
    response = await http.request(
        "POST",
        url,
        headers={
            "Content-Type": "application/soap+xml; charset=utf-8",
            "API-Operation": operation.name,
            "Accept-Encoding": "gzip",
        },
        content=build_envelope(connection, operation, payload),
        idempotent=True,
    )
    check_response(response)
    data = _result(response)
    code, text = _error(data)
    if code == "104":
        raise SupplierAuthError(
            "GoGlobal rejected the agency, user name or password.", supplier_code=code
        )
    if code == "219":
        raise SupplierApiError(
            "GoGlobal search rate limit reached; try again shortly.",
            supplier_status=RATE_LIMIT_STATUS,
            supplier_code=code,
            supplier_message=text,
        )
    return AdapterResult(data=_without_credentials(data), supplier_status=response.status_code)
