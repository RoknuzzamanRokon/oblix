"""OBLIX `availability` -> DOTW searchhotels (by hotel id list).

    POST {base}/gatewayV4.dotw        (base: https://us.dotwconnect.com)

The client sends <request> as JSON in xmltodict's shape, as cache-rate-supplier searches:

    {"request": {
        "bookingDetails": {
            "fromDate": "2027-01-15", "toDate": "2027-01-16", "currency": 520,
            "rooms": {"@no": "1", "room": {"@runno": "0", "adultsCode": 1,
                      "children": {"@no": "0"}, "rateBasis": -1,
                      "passengerNationality": 19, "passengerCountryOfResidence": 19}}},
        "return": {"filters": {
            "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
            "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
            "c:condition": {"#sequence": [
                {"a:condition": {"fieldName": "hotelId", "fieldTest": "in",
                                 "fieldValues": {"fieldValue": ["30", "31"]}}},
                {"operator": "AND"},
                {"a:condition": {"fieldName": "roomOnRequest", "fieldTest": "equals",
                                 "fieldValues": {"fieldValue": 0}}}]}}}}}

"#sequence" keeps <operator> between the two <a:condition> (xml_body.dict_to_xml). OBLIX
sets command="searchhotels" and adds the customer login. Currency 520 is USD (the
account also has 492 SAR); country 19 is Bangladesh. rateBasis -1 answers, per room
type, the cheapest rate of every meal type: rateBasis id 0 room only, 1331 breakfast.
roomOnRequest 0 leaves out rooms that need the hotel's confirmation.

The answer is {"result": {"successful": "TRUE", "hotels": {"hotel": [{"@hotelid",
"rooms": {"room": {"roomType": [{"name", "rateBases": {"rateBasis": [{"@id", "total",
...}]}}]}}}]}}}; total is the net price of the stay.

50 hotel ids per search (the documented maximum; 100 answered the same); the
documentation asks for hotels of one city, mixed cities answered the same. One search
takes 1 to 4 s.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.dotw.request import call

SPEC = OperationSpec("/gatewayV4.dotw", "POST", content_type="text/xml")


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.url, payload)
