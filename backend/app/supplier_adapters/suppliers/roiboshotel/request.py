"""How Roibos operations call Juniper's web service, and how its errors become OBLIX
errors.

Every call is a SOAP 1.1 POST: <soapenv:Envelope><soapenv:Body><HotelAvail
xmlns="http://www.juniper.es/webservice/2007/"><HotelAvailRQ>...</HotelAvailRQ>
</HotelAvail></soapenv:Body></soapenv:Envelope>, with SOAPAction
"http://www.juniper.es/webservice/2007/HotelAvail".

**The client sends the request element (<HotelAvailRQ>, <HotelContentRQ>) as JSON in
xmltodict's shape**, without <Login>: attributes are "@name" keys, repeated elements
are lists. OBLIX adds <Login> as its first child, the method's defaults when they are
not sent, the method element and the SOAP envelope; names are checked and every value
is escaped (dict_to_xml). The answer is the response element (<AvailabilityRS>,
<ContentRS>) as JSON in the same shape, without the SOAP envelope.

Juniper asks for compressed answers: without "Accept-Encoding: gzip" every call answers
the error COMPRESSION.

Errors come with HTTP 200 in <Errors><Error Code=".." Text=".."/></Errors>:

- INVALID_USER_OR_PASSWORD: authentication failed.
- Any other code goes back to the client as it is (NO_AVAIL_FOUND, JP_SEARCH_ACCOMMODATION
  no hotel code known, JP_SEARCH_BOOKDATE past date, REQ_PRACTICE e.g. more than 500
  hotel codes).
- A SOAP fault (HTTP 500): supplier error carrying its faultstring; retryable unless the
  faultcode blames the request (soap:Client).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.base.xml_body import dict_to_xml, parse_xml_body, xml_to_dict
from app.supplier_adapters.suppliers.roiboshotel.auth import LOGIN_KEY, WRONG_LOGIN, login

NAMESPACE = "http://www.juniper.es/webservice/2007/"
FAULT_TEXT_LIMIT = 500
ENVELOPE = (
    '<?xml version="1.0" encoding="utf-8"?>'
    '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/">'
    "<soapenv:Header/><soapenv:Body>"
    '<{method} xmlns="' + NAMESPACE + '">{request}</{method}>'
    "</soapenv:Body></soapenv:Envelope>"
)


@dataclass(frozen=True)
class JuniperMethod:
    name: str  # the SOAP method and action: "HotelAvail"
    request: str  # its request element: "HotelAvailRQ"
    response: str  # the answer's element: "AvailabilityRS"
    defaults: dict[str, Any] = field(default_factory=dict)  # added when not sent

    @property
    def soap_action(self) -> str:
        return f'"{NAMESPACE}{self.name}"'


def _invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def build_envelope(
    connection: ResolvedConnection, method: JuniperMethod, payload: dict[str, Any]
) -> bytes:
    element = payload.get(method.request)
    if set(payload) != {method.request} or not isinstance(element, dict):
        raise _invalid(
            f'Send the Juniper <{method.request}> element as JSON: {{"{method.request}": '
            "{...}}. OBLIX adds the Login."
        )
    if LOGIN_KEY in element:
        raise _invalid(f"Do not send {method.request}.{LOGIN_KEY}: OBLIX adds it.")
    attributes = {k: v for k, v in element.items() if k.startswith("@")}
    children = {k: v for k, v in element.items() if not k.startswith("@")}
    request = {
        **{k: v for k, v in method.defaults.items() if k.startswith("@")},
        **attributes,
        LOGIN_KEY: login(connection.secrets),
        **children,
        **{k: v for k, v in method.defaults.items() if not k.startswith("@") and k not in children},
    }
    xml = dict_to_xml({method.request: request})
    return ENVELOPE.format(method=method.name, request=xml).encode()


def _child(data: Any, local_name: str) -> Any:
    """The value of the key whose name, without namespace prefix, is local_name."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key.rsplit(":", 1)[-1] == local_name:
                return value
    return None


def _body(data: Any) -> Any:
    return _child(_child(data, "Envelope"), "Body")


def error_codes(answer: Any) -> set[str]:
    errors = _child(_child(answer, "Errors"), "Error")
    items = errors if isinstance(errors, list) else [errors]
    return {str(item.get("@Code")) for item in items if isinstance(item, dict)}


def _fault(response: httpx.Response) -> tuple[str, str] | None:
    """(faultcode, faultstring) of a SOAP fault, or None."""
    try:
        fault = _child(_body(xml_to_dict(response.content)), "Fault")
    except SupplierApiError:
        return None
    values = []
    for name in ("faultcode", "faultstring"):
        value = _child(fault, name)
        if isinstance(value, dict):
            value = value.get("#text")
        values.append(str(value).strip() if value else "")
    code, text = values
    return (code, text[:FAULT_TEXT_LIMIT]) if text else None


async def call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    method: JuniperMethod,
    payload: dict[str, Any],
) -> AdapterResult:
    response = await http.request(
        "POST",
        url,
        headers={
            "Content-Type": "text/xml;charset=UTF-8",
            "SOAPAction": method.soap_action,
            "Accept": "text/xml",
            "Accept-Encoding": "gzip",
        },
        content=build_envelope(connection, method, payload),
        idempotent=True,
    )
    status = response.status_code
    if status == 500:
        fault = _fault(response)
        if fault:
            code, text = fault
            raise SupplierApiError(
                f"Roibos refused the request: {text}",
                supplier_status=500,
                supplier_code=code,
                supplier_message=text,
                # soap:Client: the request is at fault, so the same request fails again.
                retryable=not code.rsplit(":", 1)[-1].startswith("Client"),
            )
    if status == 429:
        raise SupplierApiError("Roibos rate limit exceeded.", supplier_status=429)
    check_response(response)
    wrapper = _child(_body(parse_xml_body(response)), f"{method.name}Response")
    names = {key.rsplit(":", 1)[-1] for key in wrapper} if isinstance(wrapper, dict) else set()
    if method.response not in names:
        raise SupplierApiError(
            f"Roibos answered without <{method.response}>.", supplier_status=status
        )
    answer = _child(wrapper, method.response) or {}  # an empty element is None
    if WRONG_LOGIN in error_codes(answer):
        raise SupplierAuthError("Roibos rejected the email or password.")
    return AdapterResult(data={method.response: answer}, supplier_status=status)
