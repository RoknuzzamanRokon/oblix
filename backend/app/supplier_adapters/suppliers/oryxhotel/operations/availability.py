"""OBLIX `availability` -> TassPro Search, then RoomDetails for the hotel found.

    POST {base}/api/v2/hotel/Search          (base: https://apiv2.giinfotech.ae)
    POST {base}/api/v2/hotel/RoomDetails     (the Search URL's folder, last part RoomDetails)

TassPro's Search gives each hotel's lowest price only ("rooms": null); rooms, meals and
prices come from RoomDetails, which needs the search's SessionId. So one OBLIX call
makes both: the client sends TassPro's Search body for one hotel, for example (live
2026-12-20):

    {"SearchParameter": {"HotelCode": "548119", "CountryCode": "AE", "Nationality": "AE",
                         "Currency": "USD", "CheckInDate": "2027-01-20",
                         "CheckOutDate": "2027-01-21",
                         "Rooms": {"Room": [{"RoomIdentifier": 1, "Adult": 1}]}}}

- OBLIX refuses, before any call, a body that is not {"SearchParameter": {...}}, without
  one HotelCode (several codes need one RoomDetails each: not done), CheckInDate,
  CheckOutDate, Currency, Nationality or Rooms.Room.
- DestinationCode, the PDF's "mandatory", is not needed with a HotelCode; a destination
  the hotel is not in hides it (propertyCount 0). TassProInfo (CustomerCode, RegionID)
  changed nothing for this account: the API key tells TassPro the customer.
- OBLIX then calls RoomDetails with the search's SessionId, the hotel's code from the
  search answer, and the client's Currency and Rooms (RoomDetails without Rooms answers
  errorInfo 714 "Rooms cannot be null.").

The answer is TassPro's JSON as it is:
- the hotel has rooms: RoomDetails' answer, {"errorInfo", "generalInfo" (sessionId),
  "monetary", "hotel": {"code", "name", "hotelInfo", "rooms": {"room": [{"roomName",
  "mealCode", "meal", "rateType", "rateKey", "status", "price": {"gross", "tax", "net",
  ...}}]}}}; one Dubai hotel: 122 rooms, 167 KB;
- the search found no hotel, or answered an error: Search's answer, {"errorInfo",
  "generalInfo", "audit", "monetary", "hotels": {"hotel": []}}.
"""

from __future__ import annotations

from typing import Any

from app.core.errors import ErrorCode, OblixError
from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.oryxhotel.request import call, field

SPEC = OperationSpec("/api/v2/hotel/Search", "POST")
ROOM_DETAILS = "RoomDetails"
REQUIRED = ("HotelCode", "CheckInDate", "CheckOutDate", "Currency", "Nationality")


def _refuse(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def search_parameter(payload: dict[str, Any]) -> dict[str, Any]:
    """The client's SearchParameter; refused before any call when the body cannot work."""
    parameter = payload.get("SearchParameter")
    if set(payload) != {"SearchParameter"} or not isinstance(parameter, dict):
        raise _refuse(
            'Send TassPro\'s Search body: {"SearchParameter": {...}}. OBLIX adds the API '
            "key and asks RoomDetails for the hotel found."
        )
    missing = [key for key in REQUIRED if parameter.get(key) in (None, "", [], {})]
    rooms = field(parameter.get("Rooms"), "Room")
    if not isinstance(rooms, list) or not rooms:
        missing.append("Rooms.Room")
    if missing:
        raise _refuse(
            f"TassPro's Search needs SearchParameter.{', SearchParameter.'.join(missing)}."
        )
    code = parameter["HotelCode"]
    if isinstance(code, bool) or not isinstance(code, (str, int)) or "," in str(code):
        raise _refuse(
            "Send one HotelCode per call: OBLIX asks RoomDetails for the hotel found, one "
            "call per hotel."
        )
    return parameter


def room_details_url(search_url: str) -> str:
    """RoomDetails sits next to Search: same host and folder."""
    return search_url.split("?", 1)[0].rsplit("/", 1)[0] + "/" + ROOM_DETAILS


def _found(search: dict[str, Any]) -> tuple[str | None, str | None]:
    """(session id, hotel code) of a search that found the hotel without error."""
    if field(search, "errorInfo"):
        return None, None
    session = field(field(search, "generalInfo"), "sessionId")
    hotels = field(field(search, "hotels"), "hotel")
    if not session or not isinstance(hotels, list) or not hotels:
        return None, None
    code = field(hotels[0], "code")
    return str(session), (str(code) if code not in (None, "") else None)


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    parameter = search_parameter(payload)
    search_url = connection.endpoint(SupplierOperation.AVAILABILITY).url
    search = await call(connection, http, search_url, payload)
    session, code = _found(search.data)
    if session is None or code is None:
        return search
    body = {
        "SessionId": session,
        "SearchParameter": {
            "HotelCode": code,
            "Currency": parameter["Currency"],
            "Rooms": parameter["Rooms"],
        },
    }
    return await call(connection, http, room_details_url(search_url), body)
