"""OBLIX `content` -> Agoda content feed (datafeeds getfeed). Feed 19 is the full
information of one hotel.

    GET https://affiliatefeed.agoda.com/datafeeds/feed/getfeed?feed_id=19&mhotel_id=<id>

The client sends {"mhotel_id": 12345}. `feed_id` defaults to 19; other feed parameters
pass through unchanged. OBLIX adds site_id and apikey from the connection's credentials,
so the client must not send them.

Agoda answers XML. OBLIX returns it as JSON in the shape xmltodict gives
({"Hotel_feed_full": {...}}), the same as formatting_api's fetch_agoda_raw.

The feed lives on its own host, so this operation carries it as its default base URL;
the connection's base URL is the availability host.
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.agoda.request import call_feed

FEED_HOST = "https://affiliatefeed.agoda.com"
SPEC = OperationSpec("/datafeeds/feed/getfeed", "GET", default_base_url=FEED_HOST)

HOTEL_FEED_ID = 19
_FROM_CREDENTIALS = ("site_id", "apikey")


def _invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    if any(key.lower() in _FROM_CREDENTIALS for key in payload):
        raise _invalid("Do not send site_id or apikey: OBLIX adds them from the credentials.")
    params = {"feed_id": HOTEL_FEED_ID, **payload}
    if str(params["feed_id"]) == str(HOTEL_FEED_ID) and not params.get("mhotel_id"):
        raise _invalid("'mhotel_id' is required: the Agoda hotel ID, for example 12345.")
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await call_feed(connection, http, endpoint.url, params)
