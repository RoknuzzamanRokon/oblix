"""OBLIX `content` -> Restel service 15, hotel information.

    POST {base}/xml/listen_xml.jsp

The client sends <parametros> as JSON, as formatting_api's fetch_restel_raw asks:

    {"parametros": {"codigo": "123456"}}

idioma 2 (English) is added when not sent. The answer is Restel's XML as JSON,
{"respuesta": {"parametros": {"hotel": {...}}}}: the same dict fetch_restel_raw returns.
An unknown hotel answers respuesta/parametros/error, which goes back as it is.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.restel.request import RestelService, call

SPEC = OperationSpec("/xml/listen_xml.jsp", "POST", "application/x-www-form-urlencoded")
SERVICE = RestelService(15, "Servicio de informacion de hotel", {"idioma": 2})


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call(connection, http, endpoint.url, SERVICE, payload)
