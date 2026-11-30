"""How Restel operations call the supplier.

Every call is a form POST to listen_xml.jsp: the credentials as form fields and the
request as the field "xml",

    <peticion><tipo>110</tipo><nombre>..</nombre><agencia>..</agencia>
              <parametros>..</parametros></peticion>

The client sends only <parametros>, as JSON in xmltodict's shape:

    {"parametros": {"hotel": "123456#234567", "fechaentrada": "01/15/2027", ...}}

OBLIX adds tipo, nombre and agencia, the service's default parameters the client did not
send, and (for availability) afiliacion and usuario. Restel answers XML (ISO-8859-1),
which OBLIX returns as JSON in xmltodict's shape: {"respuesta": {...}}.

Restel reports errors with HTTP 200, in respuesta/param/error (service 110 and the
credential check) or respuesta/parametros/error (service 15). "Identificación Incorrecta"
becomes an OBLIX authentication error; any other error goes back to the client as it is,
because it is about the client's request (error 12: hotel list too long).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from xml.sax.saxutils import escape

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.adapter import AdapterResult, check_response
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.exceptions import SupplierApiError, SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.base.xml_body import dict_to_xml, parse_xml_body
from app.supplier_adapters.suppliers.restel.auth import (
    USER_PARAMETROS,
    form_fields,
    user_parametros,
)

AGENCIA = "Agencia Prueba"
CREDENTIAL_ERROR = "identificaci"  # "Identificación Incorrecta", accent left out


@dataclass(frozen=True)
class RestelService:
    tipo: int
    nombre: str  # sent without accents
    defaults: dict[str, Any] = field(default_factory=dict)  # <parametros> if not sent
    with_user: bool = False  # add afiliacion and usuario to <parametros>


def _invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def _parametros(payload: dict[str, Any]) -> dict[str, Any]:
    parametros = payload.get("parametros")
    if set(payload) != {"parametros"} or not isinstance(parametros, dict):
        raise _invalid(
            'Send the Restel <parametros> element as JSON: {"parametros": {...}}. '
            "OBLIX adds tipo, nombre, agencia and the credentials."
        )
    return parametros


def build_xml(
    connection: ResolvedConnection, service: RestelService, payload: dict[str, Any]
) -> str:
    parametros = {**service.defaults, **_parametros(payload)}
    if service.with_user:
        sent = [name for name in USER_PARAMETROS if name in parametros]
        if sent:
            raise _invalid(
                f"Do not send {' or '.join(sent)}: OBLIX adds them from the connection's "
                "credentials."
            )
        parametros.update(user_parametros(connection.secrets))
    return (
        '<?xml version="1.0" encoding="UTF-8"?><peticion>'
        f"<tipo>{service.tipo}</tipo><nombre>{escape(service.nombre)}</nombre>"
        f"<agencia>{AGENCIA}</agencia>" + dict_to_xml({"parametros": parametros}) + "</peticion>"
    )


def _text(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(_text(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_text(item) for item in value)
    return "" if value is None else str(value)


def error_text(data: dict[str, Any]) -> str | None:
    """The text of respuesta/param/error or respuesta/parametros/error, or None."""
    respuesta = data.get("respuesta")
    if not isinstance(respuesta, dict):
        return None
    for block_name in ("param", "parametros"):
        block = respuesta.get(block_name)
        if isinstance(block, dict) and "error" in block:
            return " ".join(_text(block["error"]).split())
    return None


async def call(
    connection: ResolvedConnection,
    http: SupplierHttp,
    url: str,
    service: RestelService,
    payload: dict[str, Any],
) -> AdapterResult:
    form = {**form_fields(connection.secrets), "xml": build_xml(connection, service, payload)}
    response = await http.request(
        "POST", url, headers={"Accept-Encoding": "gzip"}, data=form, idempotent=True
    )
    check_response(response)
    data = parse_xml_body(response)
    if "respuesta" not in data:
        raise SupplierApiError(
            "Restel returned an answer without <respuesta>.", supplier_status=response.status_code
        )
    error = error_text(data)
    if error is not None and CREDENTIAL_ERROR in error.casefold():
        raise SupplierAuthError("Restel rejected the codigousu, clausu or afiliacio.")
    return AdapterResult(data=data, supplier_status=response.status_code)
