"""OBLIX `availability` -> Roibos (Juniper) HotelAvail.

    POST {base}/webservice/jp/operations/availtransactions.asmx
    (base: https://juniper-xmlcredit.roibos.com)

The client sends <HotelAvailRQ> without <Login>, as JSON in xmltodict's shape, as
cache-rate-supplier searches:

    {"HotelAvailRQ": {
        "Paxes": {"Pax": [{"@IdPax": "1", "Age": 30}, {"@IdPax": "2", "Age": 30}]},
        "HotelRequest": {
            "SearchSegmentsHotels": {
                "SearchSegmentHotels": {"@Start": "2027-01-15", "@End": "2027-01-16"},
                "CountryOfResidence": "BD",
                "HotelCodes": {"HotelCode": ["JP046300", "JP046301"]}},
            "RelPaxesDist": {"RelPaxDist": {"RelPaxes": {"RelPax": [{"@IdPax": "1"},
                                                                   {"@IdPax": "2"}]}}}}}}

OBLIX adds, when not sent: Version "1.1", Language "En", and AdvancedOptions
(ShowHotelInfo false, ShowOnlyBestPriceCombination false, TimeOut 20000). A client that
sends its own AdvancedOptions sends all of it: with ShowOnlyBestPriceCombination true
(or missing, if Juniper's default is true) a search of several hotels answers only the
cheapest option of each hotel (cache-rate-supplier: 100 hotels, 71 options in all).

The answer is {"AvailabilityRS": {"Results": {"HotelResult": [{"@Code", "HotelOptions":
{"HotelOption": [{"@Status", "Board": {"@Type"}, "Prices": {"Price": {"@Currency",
"TotalFixAmounts": {"@Nett"}}}, "HotelRooms": ...}]}}]}}}. Board Type "SA" room only,
"AD" bed and breakfast; Status "OK" bookable, "RQ" on request.

Up to 500 hotel codes (501: REQ_PRACTICE), but big searches answer fewer hotels: 100 per
search is used (about 5-7 s, about 1.2 MB).
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.roiboshotel.request import JuniperMethod, call

SPEC = OperationSpec(
    "/webservice/jp/operations/availtransactions.asmx", "POST", content_type="text/xml"
)
METHOD = JuniperMethod(
    name="HotelAvail",
    request="HotelAvailRQ",
    response="AvailabilityRS",
    defaults={
        "@Version": "1.1",
        "@Language": "En",
        "AdvancedOptions": {
            "ShowHotelInfo": False,
            "ShowOnlyBestPriceCombination": False,
            "TimeOut": 20000,
        },
    },
)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await call(connection, http, endpoint.url, METHOD, payload)
