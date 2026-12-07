"""OBLIX `content` -> eLong hotel.static.info (one hotel).

    GET {base}/rest?method=hotel.static.info&...

The client sends hotel.static.info's data object, as raw_content_create's
raw_data_collection_into_server.py asks:

    {"Request": {"HotelId": "61790171"}}

From Version 1.6 eLong needs Request.Options, the parts to answer: 1 Detail,
2 Suppliers, 3 Rooms, 4 Images, 5 TelList, 6 HotelTags / RoomTags. OBLIX asks for all
of them ("1,2,3,4,5,6") when the client does not send Options. A Request without
HotelId is refused before any call.

The answer is eLong's JSON as it is: {"Code": "0", "Result": {"Detail", "Rooms",
"Images", ...}, "Guid"}; formatting_api reads Detail, Rooms, Images and Review. An
unknown hotel answers a Code such as "H011002|The hotel is illegal".
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.elonghotel.request import Method, call

SPEC = OperationSpec("/rest", "GET")
METHOD = Method("hotel.static.info", required=("HotelId",), defaults={"Options": "1,2,3,4,5,6"})


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call(connection, http, endpoint.url, METHOD, payload)
