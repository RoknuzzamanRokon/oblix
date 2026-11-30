# GoGlobal

Everything OBLIX relies on about GoGlobal's XML web service, and where each fact came
from. The code in the folder above follows this file. When a fact changes, update this
file and the code in the same change.

**Status:** built on 2026-11-29 from two integrations that already work against
GoGlobal, and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real
credentials.

Never save the agency, user or password here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/goglobal_rate.py` (`build_request`, `read_answer`, `fetch_hotels`) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_goglobal_raw`) |
| Error format | live call with made-up credentials, 2026-11-29 |

GoGlobal documentation links: _to add_.

## Environment

| Base URL | Allowed host |
|---|---|
| `https://innovatesolution.xml.goglobal.travel` | `innovatesolution.xml.goglobal.travel` |

Both operations post to `{base}/xmlwebservice.asmx`. The host carries the agency's own
sub-domain; `xml.goglobal.travel` answers too.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `agency`, `username`, `password` (sources:
  `GOGLOBAL_AGENCY`, `GOGLOBAL_USER`, `GOGLOBAL_PASSWORD`).
- They go inside every request, in `<Root><Header>`:
  `<Agency>`, `<User>`, `<Password>`, `<Operation>`, `<OperationType>Request`.
- GoGlobal echoes `Agency` and `User` in the answer's `Header`; OBLIX removes them (and
  `Password`, which comes back empty) before the answer reaches the client.

## Request format

Every call is a SOAP 1.2 `MakeRequest` (`Content-Type: application/soap+xml;
charset=utf-8`, plus `API-Operation: <operation>`) with `<requestType>` and an
`<xmlRequest>` holding `<Root><Header/><Main/></Root>` in a CDATA section.

**Clients send only `<Main>`, as JSON in xmltodict's shape**: attributes are `@name`
keys, repeated elements are lists, text with attributes is `#text`. OBLIX builds the XML
from it (names checked, every value escaped), adds the Header and the SOAP envelope.

| OBLIX operation | GoGlobal operation | requestType | Main defaults |
|---|---|---|---|
| `availability` | `HOTEL_SEARCH_REQUEST` | 11 | `@Version` 2.4, `@ResponseFormat` JSON |
| `content` | `HOTEL_INFO_REQUEST` | 6 | `@Version` 2.2 |
| connection test | `HOTEL_INFO_REQUEST` for hotel 1 | 6 | |

Defaults apply only when the client does not send that attribute.

### availability

```json
{
  "Main": {
    "@Currency": "USD",
    "SortOrder": 1,
    "Nationality": "ES",
    "Hotels": { "HotelId": [12345, 67890] },
    "ArrivalDate": "2027-01-15",
    "Nights": 2,
    "Rooms": { "Room": { "@Adults": 2, "@RoomCount": 1, "@ChildCount": 0 } }
  }
}
```

becomes, inside the CDATA:

```xml
<Main Version="2.4" ResponseFormat="JSON" Currency="USD"><SortOrder>1</SortOrder>
<Nationality>ES</Nationality><Hotels><HotelId>12345</HotelId><HotelId>67890</HotelId></Hotels>
<ArrivalDate>2027-01-15</ArrivalDate><Nights>2</Nights>
<Rooms><Room Adults="2" RoomCount="1" ChildCount="0"/></Rooms></Main>
```

- Up to 500 `HotelId` (501 gives error 144), in at most about 150 cities (200 gave error
  220). cache-rate-supplier sends 500 hotels from at most 100 cities; one search takes
  10 to 17 seconds.
- Answer (JSON, as GoGlobal sends it): `Header`, `Hotels[]` with `HotelCode` and
  `Offers[]` (`TotalPrice`, `Currency`, `RoomBasis` RO / BB, `Rooms`).

### content

```json
{ "Main": { "InfoHotelId": 12345, "InfoLanguage": "en" } }
```

- Answer: GoGlobal's XML as JSON, `{"Root": {"Header": {...}, "Main": {...}}}`: the
  same dict formatting_api's `fetch_goglobal_raw` returns.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_goglobal_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/goglobal/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"Main": {"@Currency": "USD", "SortOrder": 1, "Nationality": "ES",
                "Hotels": {"HotelId": [12345, 67890]},
                "ArrivalDate": "2027-01-15", "Nights": 2,
                "Rooms": {"Room": {"@Adults": 2, "@RoomCount": 1, "@ChildCount": 0}}}}'
```

- Only `<Main>`, as JSON: `@name` keys are attributes. OBLIX builds the SOAP request.
- Up to 500 `HotelId`, in at most about 150 cities.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/goglobal/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"Main": {"InfoHotelId": 12345, "InfoLanguage": "en"}}'
```

## Errors

GoGlobal answers HTTP 200 and reports errors in `Main/Error`, as JSON
(`{"Code": "219", "Message": ...}`) or XML (`<Error code="104">`), with
`Header/OperationType` = `Error`.

| Code | Meaning | OBLIX |
|---|---|---|
| 104 | "Invalid Agency Header Details!" (agency, user or password) | authentication failed |
| 219 | "Search Rate Limit Reached" | supplier error; cache-rate-supplier waits 15 s |
| 144 | more than 500 hotels | returned to the client as it is |
| 220 | "Max Destinations in request was exceeded" | returned to the client as it is |
| other | | returned to the client as it is |

A SOAP fault or another HTTP status is a supplier error with that status.

## Open questions

- GoGlobal documentation links and the real search rate limit.
- Error codes for an IP that is not allowed, if GoGlobal checks IPs.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-29 | HOTEL_INFO_REQUEST with made-up credentials | HTTP 200, XML `Error code="104"`, `Header` echoing Agency and User: as the code expects |
