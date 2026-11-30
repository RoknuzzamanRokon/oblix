"""OBLIX `availability` -> Paximum PriceSearch (hotels).

    POST {base}/v2/api/productservice/pricesearch      (base: https://service.paximum.com)

The client sends Paximum's PriceSearch body, as cache-rate-supplier searches:

    {"Products": ["100021", "339163"], "roomCriteria": [{"adult": 2}],
     "nationality": "BD", "checkIn": "2027-01-15", "night": 1, "currency": "USD"}

(or "arrivalLocations": [{"id": "23494", "type": 2}] in place of "Products"). OBLIX adds
the defaults below when they are not sent:

- productType 2: hotel.
- checkAllotment / checkStopSale true, getOnlyDiscountedPrice false.
- getOnlyBestOffers false: with true Paximum gives only the cheapest offer of each hotel
  (RO or BB, never both), as cache-rate-supplier found.
- culture "en-US".

The answer is Paximum's JSON as it is: {"header": {"success", "messages"}, "body":
{"hotels": [{"id", "provider", "offers": [...]}]}}. No price for any hotel: success
false with the message PriceNotFound.

1000 hotels per search answered about 3.7 MB in about 5 s; 2000 answered 12.7 MB, more
than OBLIX accepts (10 MB).
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.paximumhotel.request import post

SPEC = OperationSpec("/v2/api/productservice/pricesearch", "POST")
DEFAULTS: dict[str, Any] = {
    "productType": 2,
    "checkAllotment": True,
    "checkStopSale": True,
    "getOnlyDiscountedPrice": False,
    "getOnlyBestOffers": False,
    "culture": "en-US",
}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    return await post(connection, http, endpoint.url, DEFAULTS, payload)
