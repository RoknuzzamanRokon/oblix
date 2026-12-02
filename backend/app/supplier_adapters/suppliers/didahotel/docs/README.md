# DidaTravel

Everything OBLIX relies on about DidaTravel's rate API and static content API, and where
each fact came from. The code in the folder above follows this file. When a fact
changes, update this file and the code in the same change.

**Status:** built on 2026-12-01 from two integrations that already work against Dida,
and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the credentials here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/didahotel_rate.py` (`fetch_hotels`), `RUN_RATES.md` |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_didahotel_raw`); `raw_content_create/supplier/dida/` (hotel list, countries, how the Basic key is made) |
| Error format, `$format`, routes | live calls with made-up credentials, 2026-12-01 |

No public documentation was used.

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Searches (connection base URL) | `https://apiint.didatravel.com` + `/api/rate/pricesearch` | `apiint.didatravel.com` |
| Content (fixed in the adapter) | `https://static-apiint.didatravel.com` + `/api/v1/hotel/details` | `static-apiint.didatravel.com` |

Content goes to another host than searches, so **both hosts must be allowed**. Content's
URL is the operation's own default base URL; a connection can still override it.

No IP whitelist: it works from the office PC (RUN_RATES.md).

## Authentication

Two APIs, two accounts (cache-rate-supplier: the static API's `DIDA_USERNAME` /
`DIDA_PASSWORD` belong to another Dida account than the rate API's ClientID /
LicenseKey). OBLIX auth type: `custom` (`../auth.py`). Credentials per connection:

| Key | Used by | Source |
|---|---|---|
| `client_id` | rate API, `Header.ClientID` in the body | `DIDA_CLIENT_ID` |
| `license_key` | rate API, `Header.LicenseKey` in the body | `DIDA_LICENSE_KEY` |
| `static_username` | static API, HTTP Basic | `DIDA_USERNAME` |
| `static_password` | static API, HTTP Basic | `DIDA_PASSWORD` |

formatting_api keeps the static API's Basic value already encoded as `DIDA_API_KEY`
(base64 of `username:password`); OBLIX stores the two parts and encodes them.

- Rate API, wrong ClientID or LicenseKey: HTTP 200 `{"Error": {"Code": "2017",
  "Message": "No Client Auth found for ClientID .."}}` (or "Invalid LicenseKey ..").
- Static API, wrong or missing Basic: HTTP 401 `{"code": "1", "messages": ["Invalid
  authorization (1)."]}` / `["Authorization is required."]`.
- The connection test checks both: a search for hotel id 1, 30 days ahead (only 2017 or
  an HTTP error fails it; "no room" does not), then the details of hotel id 1.

## Request format

The client sends Dida's own JSON body.

| OBLIX operation | Dida | Client sends | OBLIX adds |
|---|---|---|---|
| `availability` | rate/pricesearch | the search body, without `Header` | `Header` (ClientID, LicenseKey); the query `$format=json` |
| `content` | hotel/details (static API) | `{"hotelIds": [..]}` | the Basic authorization; `language` "en-US" when not sent |

`$format=json` matters: without it the rate API reads the body as XML and answers
`<Error><Code>-2</Code><Message>Invalid Request Parameter:There is an error in XML
document (1, 1).</Message></Error>`. OBLIX sends it as `%24format=json`, which Dida reads
the same (checked live).

### availability

```json
{
  "HotelIDList": ["123", "456"],
  "CheckInDate": "2027-01-15",
  "CheckOutDate": "2027-01-16",
  "IsRealTime": { "Value": true, "RoomCount": 1 },
  "RealTimeOccupancy": { "AdultCount": 1, "ChildCount": 0, "ChildAgeDetails": [] },
  "Currency": "USD",
  "Nationality": "SA"
}
```

- At most **50** hotel ids per search (51: `2021` IncorrectHotelCount); 50 / 25 / 10 per
  search answered nearly the same hotels. One search takes 5 to 7 s and answers about
  0.4 MB gzip on the wire: every rate plan of every hotel (no field filter).
- `LowestPriceOnly` cannot be used with `IsRealTime` (`-2` Invalid Request Parameter).
- Answer: `{"Success": {"PriceDetails": {"HotelList": [{"HotelID", "RatePlanList":
  [{"RoomName", "RatePlanName", "TotalPrice", "Currency", "RoomStatus", "PriceList":
  [{"MealType", "Price"}]}]}]}}}`. `TotalPrice` is the whole stay (the sum of
  `PriceList[].Price`); `ExcludedFeeList` (e.g. city tax paid at the hotel) is not in
  it. `MealType` 1 room only, 2 bed and breakfast (also seen: 3, 4, 5, 7); `RoomStatus` 1
  available.

### content

```json
{ "hotelIds": [123] }
```

- formatting_api sends one hotel per call and counts an answer without `data` as "no
  data found". Whether several ids per call work is not checked.
- Answer: Dida's JSON as it is, `{"data": [...], ...}`.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel ids are examples: take real ones from
`s_didahotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/didahotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"HotelIDList": ["123", "456"], "CheckInDate": "2027-01-15", "CheckOutDate": "2027-01-16",
       "IsRealTime": {"Value": true, "RoomCount": 1},
       "RealTimeOccupancy": {"AdultCount": 1, "ChildCount": 0, "ChildAgeDetails": []},
       "Currency": "USD", "Nationality": "SA"}'
```

- At most 50 hotel ids per search; do not send `Header`.

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/didahotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"hotelIds": [123]}'
```

## Errors

| Dida answer | OBLIX |
|---|---|
| Rate API `2017` | authentication failed: client ID or license key |
| Rate API `2005` (no available room), `2003` (incorrect date), `2021` (more than 50 hotels), `-2` (invalid request parameter), any other code | returned to the client as it is |
| Static API HTTP 401 / 403 | authentication failed: static username or password |
| HTTP 429 / other | rate limit / supplier error with the status |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotel ids per search | 50 (API maximum) | didahotel_rate.py |
| Searches at the same time | 8 used; 4 gave about 40 a minute, 8: 90, 16: 180, 24 / 32: 210; 250 searches in a row at 16: no errors, no rate limit | didahotel_rate.py, RUN_RATES.md |
| Answer size | about 0.4 MB gzip per search of 50 hotels; OBLIX refuses answers over 30 MB (uncompressed) | didahotel_rate.py, OBLIX settings |

## Open questions

- How many `hotelIds` one hotel/details call takes.
- Whether the rate API answers HTTP errors in any case (only HTTP 200 seen).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-12-01 | rate/pricesearch with and without `$format=json`; hotel/details with a made-up Basic and without one | `{"Error": {"Code": "2017", "Message": "No Client Auth found for ClientID .."}}`; without `$format`: XML `-2`; details: HTTP 401 "Invalid authorization (1)." / "Authorization is required." |
| 2026-12-01 | Both operations and the connection test through the adapter and OBLIX's HTTP client, made-up credentials | authentication failed on each API, as expected; `%24format=json` answered JSON |
