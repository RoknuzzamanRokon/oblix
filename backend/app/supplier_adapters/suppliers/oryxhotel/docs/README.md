# Oryx (TassPro, Global Innovations)

Everything OBLIX relies on about TassPro's hotel API, and where each fact came from. The
code in the folder above follows this file. When a fact changes, update this file and
the code in the same change.

**Status:** built on 2026-12-20 from TassPro's PDF (Hotel Service API V2, version 2.0.1)
and formatting_api's content call, listed in `BUILTIN_MODULES`. The calls were tried live
from the OBLIX server with a probe script (Python urllib), not yet through OBLIX itself
(see the Verification log).

Never save the API key here: it belongs in the dashboard (connection > Credentials).

**The name:** `oryxhotel` in OBLIX (slug), formatting_api (`oryxhotel`) and the database
(`s_oryxhotel_master`, `r_oryxhotel_hotel_list`, `r_oryxhotel_destination_info`). TassPro
is Global Innovations' platform (giinfotech.ae); its answers name the supplier
`ArabianOryx` (`supplierShortCode`, group code 175).

## Sources

| What | Where |
|---|---|
| Endpoints, request and answer fields, meal codes, region ids | TassPro PDF "Hotel Service API V2 Documentation" 2.0.1 (30/06/2025), given by the user on 2026-12-20 |
| `ApiKey` header (not in the PDF), content call, "no data" rule | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_oryxhotel_raw`) |
| Content fields used | `formatting_api/routes/hotelFormattingData.py` (`oryxhotel`) |
| Hotel ids and destinations | itt_rokon_mapping2: `s_oryxhotel_master`, `r_oryxhotel_hotel_list`, `r_oryxhotel_destination_info` |
| Answer shapes, errors, times, sizes | live probes from the OBLIX server, 2026-12-20 (Verification log) |

**The PDF and the live API differ:** the PDF shows PascalCase names (`ErrorInfo`,
`GeneralInfo`, `Hotels`); the API answers camelCase (`errorInfo`, `generalInfo`,
`hotels`). OBLIX reads both. Requests are sent in the PDF's PascalCase, which works.

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Connection base URL | `https://apiv2.giinfotech.ae` | `apiv2.giinfotech.ae` |

The PDF lists one host for everything, the static content API included, and gives a test
key (registered currency USD) for the same host. Only the account's key was tried from the
server.

### IP whitelist

TassPro lets in only IP addresses Global Innovations has whitelisted. The OBLIX server's
address is whitelisted; the user's PC is not (user, 2026-12-20). **A server that is not
whitelisted gets no answer at all: the TCP connection times out** (from the PC, every key,
2026-12-20). OBLIX then answers `SUPPLIER_TIMEOUT`, not an authentication failure; the
connection test says to check the whitelist. `apiv2.giinfotech.ae` has an IPv4 address
only (194.164.30.194, no AAAA record, 2026-12-20), so the contract does not need
`ipv4_only`.

## Authentication

- OBLIX auth type: `custom` (`../request.py`). No token, no login call.
- Credential per connection: `api_key` (source: `ORYX_CLIENT_SECRET` in formatting_api's
  `.env`, 24 characters).
- Every call is a `POST` of JSON with the header `ApiKey: <key>`.
- `ORYX_CLIENT_ID` (4 digits) is the account's customer code, the PDF's
  `TassProInfo.CustomerCode`. Not needed: searches without `TassProInfo` answer the
  same (live, 2026-12-20), and TassPro fills `generalInfo.customerCode` from the key.
- Wrong key: HTTP 200 with the error in the body. Content: `isSuccess` false,
  `statusCode` 401, "Invalid apikey exception! Please provide the correct apikey in the
  request header." Search: `errorInfo` `{"code": null, "description": "Unauthorized
  Access or invalid connection! Please contact your partner for further details."}`.
- The connection test asks HotelInfo for hotel 4999 (Jumeirah Beach Hotel): it proves the
  key and that the server's IP address is let in. An answer "no data" (404) still passes.

## Request format

The client sends TassPro's own body; OBLIX adds only the `ApiKey` header.

| OBLIX operation | TassPro calls | Body | Refused without |
|---|---|---|---|
| `availability` | Search, then RoomDetails | `{"SearchParameter": {...}}` with one `HotelCode` | `HotelCode` (one), `CheckInDate`, `CheckOutDate`, `Currency`, `Nationality`, `Rooms.Room` |
| `content` | HotelInfo (`hotel-Info`) | `{"hotelCode": "..."}` | `hotelCode` (or `systemId`) |

### availability

TassPro's Search gives each hotel's lowest price only (`rooms` null). Rooms, meals and
prices come from RoomDetails, which needs the search's `SessionId`. So one OBLIX call
makes both:

1. `POST {base}/api/v2/hotel/Search` with the client's body.
2. When the search found the hotel (no `errorInfo`, a `sessionId`, `hotels.hotel` not
   empty): `POST` RoomDetails, the Search URL's sibling (same folder, last part
   `RoomDetails`, so an overridden Search path moves it too), with
   `{"SessionId", "SearchParameter": {"HotelCode" (from the search answer), "Currency",
   "Rooms"}}` (the client's Currency and Rooms).

```json
{
  "SearchParameter": {
    "HotelCode": "548119",
    "CountryCode": "AE",
    "Nationality": "AE",
    "Currency": "USD",
    "CheckInDate": "2027-01-20",
    "CheckOutDate": "2027-01-21",
    "Rooms": { "Room": [{ "RoomIdentifier": 1, "Adult": 1 }] }
  }
}
```

- **One hotel per call.** Search takes several codes, comma separated (`"548119,4999"`
  found both, 2026-12-20), but each needs its own RoomDetails: OBLIX refuses a comma or a
  list in `HotelCode`.
- `DestinationCode` (the PDF's "mandatory") is not needed with a `HotelCode`: the search
  found the hotel without it, and with the hotel's own destination (`968-160`) or its
  parent (`160-0`). **A destination the hotel is not in hides it** (`604-0`, Abu Dhabi:
  `propertyCount` 0). The hotel's destination is `DestinationId` in
  `r_oryxhotel_hotel_list`; `s_oryxhotel_master` has none.
- `TassProInfo` (`CustomerCode`, `RegionID`): without it, or with `RegionID` 999, the
  answer was the same as with the account's code and region 123 (2026-12-20). The PDF's
  region ids by nationality (AE 123, BD 151, ...) are not needed for this account.
- Dates: `2027-01-20` and `2027-01-20T00:00:00` both work.
- `Rooms.Room[]`: `RoomIdentifier`, `Adult` (at most 9), `Children` (`Count`,
  `ChildAge[]` with `Identifier` and `Text`; at most 4, ages 1-17); at most 6 rooms
  (PDF). RoomDetails without `Rooms` answers `errorInfo` 714 "Rooms cannot be null."
- `CountryCode`: always sent in the tests (`AE`); whether TassPro needs it is an open
  question, so OBLIX does not require it.

The answer is TassPro's JSON as it is, in one of two shapes:

- **The hotel was found:** RoomDetails' answer, `{"errorInfo", "generalInfo"
  ("sessionId"), "monetary", "hotel": {"code", "name", "hotelInfo", "rooms": {"room":
  [...]}}}`. Each room: `roomName`, `mealCode`, `meal`, `sMeal` (the source's own meal
  text, e.g. "Free WiFi"), `rateType` ("Non Refundable" / "Non-Refundable"), `rateKey`,
  `status` ("Available"), `price` (`gross`, `tax`, `net`, `supplierNet`,
  `supplierCurrency`, `commission`, ...), `roomIdentifier`, `groupCode`,
  `marriageIdentifier`, `policies`.
- **No hotel found, or a search error:** Search's answer, `{"errorInfo", "generalInfo",
  "audit" ("propertyCount"), "monetary", "hotels": {"hotel": []}}`.

Reading the rooms:

- **Price:** `price.net` = `gross` + `tax` (40.41 + 9.10 = 49.51), per room for the whole
  stay, in the search's `Currency` (`monetary.currency.code`; `price.currency` was null).
  Commission 0 for this account.
- **Board:** `mealCode` (RO, BB, HB, FB, AI, ...: the PDF's mapped meal plans). When
  `mealCode` is null, the PDF says to read `meal` ("Room Only", "Bed and Breakfast").
  `sMeal` is the source's text, not a board.
- **Search's `minPrice` is not always the lowest room:** for 548119 it was 49.51 while
  RoomDetails had a room at 47.86 (2026-12-20). Read the rooms.
- One Dubai hotel answered 122 rooms (167 KB), the same room from several sources (the
  `rateKey`s have different forms).

### content

```json
{ "hotelCode": "4999" }
```

- `hotelCode` and `systemId` are the same field (PDF); it is the `SystemId` of
  HotelsInfoByDestinationId and the `hotel_id` of `s_oryxhotel_master` (2,000 of 2,000
  matched, 2026-12-20).
- Answer: `{"isSuccess", "statusCode", "exceptionMessage", "errors", "generalInfo",
  "hotelInformation": {"systemId", "name", "address", "geocode", "rating",
  "imageUrls", "masterHotelAmenities", "masterRoomAmenities", ...}}`, 12.6 KB for 4999.
- A hotel TassPro has no data for: `isSuccess` false, `statusCode` 404, "No results
  found! Please contact your partner for further information." formatting_api counts it
  as no data.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel ids are examples (Dubai): take real ones from
`s_oryxhotel_master` (`hotel_id`, itt_rokon_mapping2; 350,923 hotels on 2026-12-20).

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/oryxhotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"SearchParameter": {"HotelCode": "548119", "CountryCode": "AE", "Nationality": "AE",
       "Currency": "USD", "CheckInDate": "2027-01-20", "CheckOutDate": "2027-01-21",
       "Rooms": {"Room": [{"RoomIdentifier": 1, "Adult": 1}]}}}'
```

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/oryxhotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"hotelCode": "4999"}'
```

## Errors

TassPro answers HTTP 200 for its own errors, in two shapes: `isSuccess` / `statusCode` /
`exceptionMessage` (content) and `errorInfo` `{"code", "description"}` (Search,
RoomDetails). OBLIX reads the body as JSON whatever its content type.

| TassPro answer | OBLIX |
|---|---|
| Content `statusCode` 401 "Invalid apikey exception! ..." | authentication failed: the API key |
| Search / RoomDetails `errorInfo` "Unauthorized Access or invalid connection! ..." | authentication failed: the API key |
| Content `statusCode` 429 / 500 / 502-504 with `isSuccess` false | supplier error with that status, retryable (not seen yet) |
| Content `statusCode` 404 "No results found! ..." | returned to the client as it is |
| Search `errorInfo` `err-validate-htlsrch-06` "CheckInDate is less than Current Date.", RoomDetails `714` "Rooms cannot be null.", any other `errorInfo` | returned to the client as it is (Search's or RoomDetails' answer) |
| RoomDetails with an unknown session | no error: `hotel` with every field null (returned as it is) |
| No answer (server not whitelisted) | `SUPPLIER_TIMEOUT` (the connection test points at the whitelist) |
| HTTP 401 / 403 | authentication failed |
| HTTP 429 / other | rate limit / supplier error with the status |
| A body that is not a JSON object | supplier error "TassPro did not return JSON" |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotels per OBLIX availability call | 1 (Search takes several; RoomDetails one) | adapter |
| Rooms / adults / children | 6 rooms, 9 adults and 4 children a room, child ages 1-17 | PDF |
| Time | Search 1.6-3.0 s, RoomDetails 2.0 s, content 1.1 s; a whole destination (Dubai, 1,079 hotels) 14.1 s | live 2026-12-20 |
| Answer size | RoomDetails 167 KB (122 rooms), Search 1 KB a hotel, Dubai 670 KB; OBLIX refuses over 30 MB | live 2026-12-20 |
| Timeout | each of the two calls gets the connection's timeout: with a client that waits 120 s (cache-rate-supplier), keep it at most 55 s | adapter |
| Calls per second | not published, none seen | |

## Open questions

- TassPro's rate limit, and how it answers when it is passed.
- How long a `SessionId` stays valid. OBLIX calls RoomDetails right after the search,
  so it does not matter for availability; an unknown session answers no error, only an
  empty hotel.
- Whether Search needs `CountryCode`, and what a wrong one does (all tests sent `AE` for
  Dubai hotels).
- Whether `RegionID` changes prices for other nationalities (the PDF says it is
  mandatory; one test with 999 changed nothing).
- Which `errorInfo` codes mean TassPro's own trouble (retryable); none seen.
- How many codes one Search takes (two worked).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-12-20 | From the user's PC: HotelInfo and Search with the account's key, the PDF's test key and a made-up key | every call: TCP connect timeout (the PC is not whitelisted) |
| 2026-12-20 | From the OBLIX server, probe script (Python urllib), account's key: HotelInfo 4999, a made-up key, hotel 999999999 | 4999: `isSuccess` true, 1.1 s, 12.6 KB. Made-up key: `statusCode` 401 "Invalid apikey exception!". Unknown hotel: `statusCode` 404 "No results found!" |
| 2026-12-20 | Same: Search 548119 (Melody Queen Hotel by Aura), 2027-01-20 to 01-21, 1 adult, USD, destination 160-0, then RoomDetails with its session | Search 2.4 s, 1 KB, `propertyCount` 1, `minPrice` 49.51 USD, `ArabianOryx`; RoomDetails 2.0 s, 167 KB, 122 rooms, all `mealCode` RO, lowest `net` 47.86 |
| 2026-12-20 | Same: RoomDetails without Rooms, RoomDetails with a made-up session | `errorInfo` 714 "Rooms cannot be null."; no error, empty `hotel` |
| 2026-12-20 | Same: Search with destination 968-160, without destination, with 604-0, with "548119,4999", dates without time, without `TassProInfo`, `RegionID` 999 | found the hotel each time (the same 49.51) except 604-0 (`propertyCount` 0); "548119,4999" found both (2.9 s) |
| 2026-12-20 | Same: Search with check-in in 2025, with a made-up key, for all of Dubai (160-0, no hotel) | `err-validate-htlsrch-06`; "Unauthorized Access or invalid connection!"; 1,079 hotels, 670 KB, 14.1 s |
