"""OBLIX `content` -> Hotelbeds Content API, Hotels.

The client's payload becomes the query string, for example
{"fields": "all", "language": "ENG", "from": 1, "to": 100, "destinationCode": "PMI"}.
Nested objects cannot be query parameters and are rejected before any call is made. The
Hotelbeds response comes back as-is.

DRAFT: path, parameters and page size to confirm in ../docs/README.md.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.hotelbeds.request import send_payload

SPEC = OperationSpec("/hotel-content-api/1.0/hotels", http_method="GET")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await send_payload(connection, http, endpoint, payload, idempotent=True)
