"""OBLIX `availability` -> Restel service 110, availability by hotel list.

    POST {base}/xml/listen_xml.jsp/api/v1/hotel/availability

The client sends <parametros> as JSON, for example (as cache-rate-supplier searches):

    {"parametros": {"hotel": "123456#234567", "pais": "ES", "pais_cliente": "ES",
                    "categoria": 0, "fechaentrada": "01/15/2027",
                    "fechasalida": "01/16/2027", "numhab1": 1, "paxes1": "1-0",
                    "edades1": null, "informacion_hotel": 0,
                    "tarifas_reembolsables": 1, "gastos": 0}}

idioma 2 (English) and comprimido 2 are added when not sent; afiliacion and usuario are
always added from the credentials, and refused from the client. The answer is Restel's
XML as JSON: {"respuesta": {"param": {"hotls": {"hot": [...]}}}}, each hot with
res/pax/hab/reg rates (cod = board, prr = price, div = currency, esr = OK / RQ).

- The hotel codes are joined with "#", at most 1750 characters (error 12): 250 codes.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.restel.request import RestelService, call

SPEC = OperationSpec(
    "/xml/listen_xml.jsp/api/v1/hotel/availability", "POST", "application/x-www-form-urlencoded"
)
SERVICE = RestelService(
    110,
    "Servicio de disponibilidad por lista de hoteles",
    {"idioma": 2, "comprimido": 2},
    with_user=True,
)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.url, SERVICE, payload)
