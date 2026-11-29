"""OBLIX `availability` -> Tourmind HotelDetail (search by hotel codes).

    POST {base}/v2/HotelDetail

The client sends the Tourmind body without RequestHeader (OBLIX adds it) and gets the
Tourmind answer back. For example, as cache-rate-supplier sends it:

    {"CheckIn": "2027-01-15", "CheckOut": "2027-01-17", "HotelCodes": [739867],
     "Nationality": "AE", "PaxRooms": [{"Adults": 2, "ChildrenAges": [], "RoomCount": 1}],
     "Timeout": 6000}

- Up to 200 HotelCodes (more gives error 102), whatever the documentation says.
- Timeout is in milliseconds; keep it below the connection's timeout.
- Tourmind's first answer often misses rates that arrive later: cache-rate-supplier asks
  every batch twice, 5 to 10 minutes apart. OBLIX asks once; a client that needs the
  lowest price has to ask again.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.tourmindhotel.request import post

SPEC = OperationSpec("/v2/HotelDetail", "POST")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await post(connection, http, endpoint.url, payload)
