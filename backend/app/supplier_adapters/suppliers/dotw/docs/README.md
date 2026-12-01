# DOTW (WebBeds, DOTWconnect V4)

Everything OBLIX relies on about DOTW's DOTWconnect V4 XML API, and where each fact came
from. The code in the folder above follows this file. When a fact changes, update this
file and the code in the same change.

**Status:** built on 2026-12-01 from two integrations that already work against DOTW,
and listed in `BUILTIN_MODULES`. Both operations tried through OBLIX with the real login
on 2026-12-01 (verification log).

Never save the credentials here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/dotw_rate.py` (`build_request`, `fetch_hotels`; error codes from "doc p.224", DOTW's PDF, not in the repositories), `RUN_RATES.md` |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_dotw_raw`, `DOTW_HOTEL_FIELDS`, `DOTW_ROOM_FIELDS`) |
| Error format, echo of the request, gzip | live calls with made-up credentials, 2026-11-30 |

No public documentation was used; DOTW's V4 PDF that cache-rate-supplier cites is not in
the repositories.

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Live (connection base URL) | `https://us.dotwconnect.com` + `/gatewayV4.dotw` | `us.dotwconnect.com` |

- Both operations post to the same gateway (source: `WEBBADS_URL`).
- **IP whitelist:** DOTW lets in only whitelisted IP addresses (error 31); the API host
  has IPv4 only, so the OBLIX server's IPv4 address must be whitelisted. A call from the
  machine used on 2026-11-30 got the login check (error 8), not error 31.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `username`, `password`, `company_code` (source:
  `WEBBADS_USERNAME`, `WEBBADS_PASSWORD`, `WEBBADS_ID`).
- They travel inside every request: `<customer><username/><password/><id/><source>1
  </source><product>hotel</product>...</customer>`. No token, no login call.
- `password` is stored plain; OBLIX sends its lowercase hex MD5. A stored value that is
  already 32 hex characters is sent as it is (formatting_api does the same for an older
  `.env` that kept the hash).
- Wrong login: error 8 "Wrong customer username or password" (also a wrong company
  code), 20, or 25 "Inactive Customer". cache-rate-supplier tries a refused login 3
  times; OBLIX reports it at once.
- The connection test asks the static content of hotel id 0, 30 days ahead: only a
  wrong login, error 31 or an HTTP error fails it.

## Request format

Every call is a POST of plain XML (no SOAP, `Content-Type: text/xml`):

```xml
<customer><username>..</username><password>MD5</password><id>..</id><source>1</source>
<product>hotel</product>[<language>en</language>]<request command="searchhotels">...</request>
</customer>
```

**Clients send `<request>` (and optionally `language`) as JSON in xmltodict's shape**:
attributes are `@name` keys, repeated elements are lists, namespaced names keep their
prefix (`c:condition`, `@xmlns:a`). OBLIX builds `<customer>` around it and sets
`command="searchhotels"`: another command (a booking) is refused. Names are checked and
every value is escaped.

xmltodict's shape keeps repeated elements together, so it cannot put `<operator>`
between two `<a:condition>`. OBLIX's `#sequence` key does: a list of one-key objects,
written as children in that order.

| OBLIX operation | DOTW command | Client sends |
|---|---|---|
| `availability` | searchhotels, with prices | `{"request": {...}}` |
| `content` | searchhotels with `noPrice` true and `fields` | `{"language": "en", "request": {...}}` |

DOTW asks for gzip ("Accept-Encoding: gzip is mandatory", cache-rate-supplier); OBLIX
always sends it.

### availability

```json
{
  "request": {
    "bookingDetails": {
      "fromDate": "2027-01-15",
      "toDate": "2027-01-16",
      "currency": 520,
      "rooms": {
        "@no": "1",
        "room": {
          "@runno": "0",
          "adultsCode": 1,
          "children": { "@no": "0" },
          "rateBasis": -1,
          "passengerNationality": 19,
          "passengerCountryOfResidence": 19
        }
      }
    },
    "return": {
      "filters": {
        "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
        "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
        "c:condition": {
          "#sequence": [
            { "a:condition": { "fieldName": "hotelId", "fieldTest": "in",
                               "fieldValues": { "fieldValue": ["455705", "4944715"] } } },
            { "operator": "AND" },
            { "a:condition": { "fieldName": "roomOnRequest", "fieldTest": "equals",
                               "fieldValues": { "fieldValue": 0 } } }
          ]
        }
      }
    }
  }
}
```

- `currency` 520 is USD (the account also has 492 SAR). `passengerNationality` /
  `passengerCountryOfResidence` are DOTW country codes: 19 is Bangladesh.
- `rateBasis` -1 answers, per room type, the cheapest rate of every meal type:
  `rateBasis` id 0 room only, 1331 breakfast, 1334 half board, 1335 full board, 1336 all
  inclusive. `roomOnRequest` 0 leaves out rooms that need the hotel's confirmation.
- **50 hotel ids per search** (the documented maximum; 25 / 50 / 100 answered the same
  hotels, 200 a few fewer). The documentation asks for hotels of one city; up to 10
  cities in one search answered the same. One search takes 1 to 4 s, 10 to 50 KB.
- Identical requests are cached by DOTW: asking again later answers the same.
- Answer: `{"result": {"successful": "TRUE", "hotels": {"hotel": [{"@hotelid", "rooms":
  {"room": {"roomType": [{"name", "rateBases": {"rateBasis": [{"@id", "total"}]}}]}}}]}}}`.
  `total` is the net price of the whole stay; `propertyFees` with `includedinprice="No"`
  (e.g. city tax paid at the hotel) are not in it.
- A hotel id DOTW does not know, or a hotel without rooms, is simply left out: with no
  hotel left the answer is still `"successful": "TRUE"`, with `"hotels": null` (not an
  error). Take the ids from `s_dotw_master`.

### content

```json
{
  "language": "en",
  "request": {
    "bookingDetails": {
      "fromDate": "2026-12-15",
      "toDate": "2026-12-16",
      "currency": 520,
      "rooms": { "@no": "1", "room": { "@runno": "0", "adultsCode": 1,
                                       "children": { "@no": "0" }, "rateBasis": -1 } }
    },
    "return": {
      "getRooms": true,
      "filters": {
        "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
        "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
        "noPrice": true,
        "c:condition": { "a:condition": { "fieldName": "hotelId", "fieldTest": "equals",
                                          "fieldValues": { "fieldValue": "455705" } } }
      },
      "fields": { "field": ["hotelName", "fullAddress", "description1", "images"],
                  "roomField": ["name", "roomInfo"] }
    }
  }
}
```

- The stay must not be in the past (error 107); formatting_api uses today and tomorrow
  (UTC, DOTW's server time).
- formatting_api's `field` list: preferred, builtYear, renovationYear, floors,
  noOfRooms, fullAddress, description1, description2, hotelName, address, zipCode,
  location, locationId, geoLocations, location1, location2, location3, cityName,
  cityCode, stateName, stateCode, countryName, countryCode, regionName, regionCode,
  attraction, amenitie, leisure, business, transportation, hotelPhone, hotelCheckIn,
  hotelCheckOut, minAge, rating, images, fireSafety, hotelPreference, direct, geoPoint,
  leftToSell, chain, lastUpdated, priority. `roomField`: name, roomInfo, roomAmenities,
  twin.
- Answer: `{"result": {"successful": "TRUE", "hotels": {"hotel": {"@hotelid", ...}}}}`.
  An unknown hotel id answers `"successful": "TRUE"` with `"hotels": {"@count": "0"}`.

### What OBLIX changes in the answer

DOTW echoes the caller in every answer: the root's `ip` attribute (OBLIX's server
address) and, in an error, `<postXml>` with the request as sent (the username and
company code; the password masked). OBLIX removes both; everything else comes back
unchanged.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The supplier's Capabilities must have `availability` and
`content` switched on (dashboard > Suppliers > dotw), or OBLIX answers
`OPERATION_NOT_SUPPORTED` before calling DOTW. The hotel ids are real ones from
`s_dotw_master` (455705 Quality Inn Dubbo International, 4944715 Red Roof Inn and Suites
Sacramento North); an id DOTW does not know answers no hotel, not an error.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/dotw/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"request": {
         "bookingDetails": {"fromDate": "2027-01-15", "toDate": "2027-01-16", "currency": 520,
           "rooms": {"@no": "1", "room": {"@runno": "0", "adultsCode": 1, "children": {"@no": "0"},
             "rateBasis": -1, "passengerNationality": 19, "passengerCountryOfResidence": 19}}},
         "return": {"filters": {
           "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
           "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
           "c:condition": {"#sequence": [
             {"a:condition": {"fieldName": "hotelId", "fieldTest": "in",
                              "fieldValues": {"fieldValue": ["455705", "4944715"]}}},
             {"operator": "AND"},
             {"a:condition": {"fieldName": "roomOnRequest", "fieldTest": "equals",
                              "fieldValues": {"fieldValue": 0}}}]}}}}}'
```

- At most 50 hotel ids per search.
- `#sequence` keeps `<operator>` between the two conditions.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/dotw/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"language": "en", "request": {
         "bookingDetails": {"fromDate": "2026-12-15", "toDate": "2026-12-16", "currency": 520,
           "rooms": {"@no": "1", "room": {"@runno": "0", "adultsCode": 1, "children": {"@no": "0"},
             "rateBasis": -1}}},
         "return": {"getRooms": true,
           "filters": {
             "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
             "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
             "noPrice": true,
             "c:condition": {"a:condition": {"fieldName": "hotelId", "fieldTest": "equals",
                                             "fieldValues": {"fieldValue": "455705"}}}},
           "fields": {"field": ["hotelName", "fullAddress", "description1", "images"],
                      "roomField": ["name", "roomInfo"]}}}}'
```

- `fromDate` must be today or later.

## Errors

DOTW answers HTTP 200 for its own errors: `<request><successful>FALSE</successful><error>
<class/><code/><postXml/><details/></error></request>`.

| DOTW answer | OBLIX |
|---|---|
| 8 / 20 (wrong username, password or company code), 25 (inactive customer) | authentication failed |
| 31 (request from an IP address DOTW has not whitelisted) | authentication failed: the OBLIX server's IPv4 address must be whitelisted |
| 900 / 901 (searches per second / per minute exceeded) | rate limit, status 429 |
| 3 / 12 (no rooms found), 107 (past date), 24 / 63 / 696 (DOTW-side failures; cache-rate-supplier retries them), 0 (unreadable request), any other code | returned to the client as it is, without `postXml` |
| HTTP 429 / other | rate limit / supplier error with the status |
| An answer without `<result>` | supplier error |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotel ids per search | 50 (documented maximum) | dotw_rate.py |
| Searches at the same time | 8 used; 4 gave about 140 a minute, 8: 230, 16: 390, no 900 / 901 errors | dotw_rate.py, RUN_RATES.md |
| Answer size | 10 to 50 KB per search of 50 hotels; OBLIX refuses answers over 10 MB | dotw_rate.py, OBLIX settings |

## Open questions

- Whether DOTW accepts `<operator>` after both conditions (xmltodict's own shape); the
  examples use `#sequence` to keep DOTW's order, which DOTW accepted (verification log).
- Whether there is a cheaper call than searchhotels for the connection test.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | searchhotels on us.dotwconnect.com, made-up login, with and without gzip; broken XML | HTTP 200, `<successful>FALSE</successful>` with code 8 "Wrong customer username or password"; the answer echoes the request in `postXml` (password masked) and the caller's IP in `@ip`. Broken XML: code 0 "No XML or invalid/corrupt/not well formatted XML request." |
| 2026-12-01 | Both operations and the connection test through the adapter and OBLIX's HTTP client, made-up login | authentication failed (error 8), as expected |
| 2026-12-01 | Both operations through OBLIX's API with the real login, example ids 30 / 31 | `"successful": "TRUE"`; availability `"hotels": null`, content `"@count": "0"`: neither id is a DOTW hotel (not in `s_dotw_master`) |
| 2026-12-01 | Both operations through the adapter with the real login and 6 active ids from `s_dotw_master` (2027-01-15, `#sequence` filter) | availability: all 6 hotels with rates (e.g. 4944715: 11 room types, room only 91.96 USD); content of 455705: hotelName, fullAddress, description1, images, rooms |
