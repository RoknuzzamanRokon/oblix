"""OBLIX `availability` -> MG Holiday SearchHotel.

    POST {base}/1.0/Hotel/SearchHotel

The client sends MG's search body without Login, for example (as cache-rate-supplier
searches):

    {"Rooms": {"Room": [{"RoomNo": 1, "NoOfAdults": "1", "NoOfChild": "0"}]},
     "Nationality": "BD", "Country": "SG", "City": "SG-SIN",
     "CheckIn": "2027-01-15", "CheckOut": "2027-01-16",
     "Hotels": {"Code": ["SG10000001", "SG10000002"]},
     "Currency": "SGD", "AvailFlag": true}

Language "En" and DetailLevel "Basic" (the smallest answer) are added when not sent.
The answer is MG's JSON as it is: {"status": true, "currency": "SGD", "hotels":
{"hotel": [{"code", "roomDetails": [{"name", "mealPlan", "netPrice", ...}]}]}}.

- One city per search: hotels of another city are not answered (JRVXML090).
- Up to about 2000 hotel codes (2500 gave JRVXML007); 100 hotels answer about 10 MB.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.mgholiday.request import post

SPEC = OperationSpec("/1.0/Hotel/SearchHotel", "POST")
DEFAULTS: dict[str, Any] = {"Language": "En", "DetailLevel": "Basic"}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await post(connection, http, endpoint.url, DEFAULTS, payload)
