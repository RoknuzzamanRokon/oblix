# Tourmind

Everything OBLIX relies on about Tourmind (TMS API 2.0), and where each fact came from.
The code in the folder above follows this file. When a fact changes, update this file
and the code in the same change.

**Status:** built on 2026-11-29 and listed in `BUILTIN_MODULES`. Both operations and
the connection test were run through OBLIX's HTTP client against Tourmind with
Tourmind's public test account.

Never save an agent code, user name or password here except Tourmind's public test
account below: the real ones belong in the dashboard (connection > Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/tourmindhotel_rate.py` (`fetch_hotels`) |
| Content | TMS API 2.0 documentation only: no existing integration fetched Tourmind content |
| Content fields used downstream | `masterData-intoDB/formating.py` (`_format_tourmindhotel_data`) |
| Documentation | https://developers.tourmind.cn/hotel-apis/ (changelog v2.0.3, 2026-08-14) |
| Live checks | calls with the public test account, 2026-11-29 |

## Environments

| Host | Notes |
|---|---|
| `https://tmsapi.tourmind.cn` | What cache-rate-supplier calls. Connection base URL; allowed host `tmsapi.tourmind.cn` |
| `https://developers.tourmind.cn` | The host in the documentation; answers the same way |

Public test account (documentation): agent code, user name and password are all
`tms_test`. It returns real static data; availability searches came back empty.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `agent_code`, `username`, `password`
  (cache-rate-supplier: `TOURMIND_AGENT_CODE`, `TOURMIND_USERNAME`, `TOURMIND_PASSWORD`).
- OBLIX adds to every request body:
  `"RequestHeader": {"AgentCode", "UserName", "Password", "RequestTime", "TransactionID"}`,
  and the headers `X-Agent-Code` and `X-Username` (documentation, "Authorization").
  `TransactionID` is a new UUID per call; Tourmind echoes it in `ResponseHeader`.
- A client payload that contains `RequestHeader` is rejected.

## Operation mapping

| OBLIX operation | Tourmind endpoint | Method and path | Code |
|---|---|---|---|
| `availability` | HotelDetail (search by hotel codes) | `POST /v2/HotelDetail` | `../operations/availability.py` |
| `content` | HotelStaticList (static data, hotel list) | `POST /v2/HotelStaticList` | `../operations/content.py` |
| connection test | HotelStaticList, one hotel of one country | `POST /v2/HotelStaticList` | `../adapter.py` |

### availability

```json
{
  "CheckIn": "2027-01-15",
  "CheckOut": "2027-01-17",
  "HotelCodes": [739867],
  "Nationality": "AE",
  "PaxRooms": [{ "Adults": 2, "ChildrenAges": [], "RoomCount": 1 }],
  "Timeout": 6000
}
```

- Up to 200 `HotelCodes`; more gives error 102. (The documentation says 20 in one place
  and 10 in another; cache-rate-supplier sends 200.)
- `Timeout` is in milliseconds. Keep it below the connection timeout.
- Optional: `IsDailyPrice` (daily prices), `Filter.MinPrice` / `Filter.MaxPrice`.
- Answer: `Hotels[]` with `HotelCode` and `RoomTypes[].RateInfos[]` (`TotalPrice`,
  `CurrencyCode`, `MealInfo.MealType`: "1" room only, "2" breakfast).
- **Tourmind's first answer often misses rates that arrive later.** cache-rate-supplier
  measured it (2026-11-22): asking again 2 to 10 minutes later finds up to a third more
  hotels at their lowest price. It asks every batch twice. OBLIX asks once; a client that
  needs the lowest price has to ask again.

### content

```json
{ "HotelIds": [739867], "Lang": "en-US" }
```

or a whole country, page by page:

```json
{ "CountryCode": "AE", "Lang": "en-US", "Pagination": { "PageIndex": 1, "PageSize": 200 } }
```

- `PageSize` at most 200 (more gives error 102). The answer's `Pagination` has
  `PageCount` and `TotalCount`.
- `CountryCode` is not needed when `HotelIds` is given (checked live).
- `Lang`: `en-US` or `zh-CN`.
- Answer: `HotelStaticListResult.Hotels[]` with `HotelId`, `Name`, `Name_CN`,
  `StarRating`, `Address`, `Address_CN`, `CountryCode`, `CityCode`, `CityName`,
  `CityNameCN`, `Latitude`, `Longitude`, `Phone`, `Description`, `AmenitiesHotel`,
  `AmenitiesRoom`, `Checkin`, `Checkout`, `Policies`, `Fees`, `Images`. About 5 KB a
  hotel, so a full page of 200 is about 1 MB.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_tourmindhotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/tourmindhotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"CheckIn": "2027-01-15", "CheckOut": "2027-01-17", "HotelCodes": [739867],
       "Nationality": "AE",
       "PaxRooms": [{"Adults": 2, "ChildrenAges": [], "RoomCount": 1}],
       "Timeout": 6000}'
```

- Up to 200 `HotelCodes`. `Timeout` is in milliseconds.
- The first answer often misses rates: ask again a few minutes later for the lowest price.

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/tourmindhotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"HotelIds": [739867], "Lang": "en-US"}'
```

- A whole country, page by page: `{"CountryCode": "AE", "Lang": "en-US", "Pagination": {"PageIndex": 1, "PageSize": 200}}`.

## Errors

Tourmind answers HTTP 200 and reports errors in the body:
`{"Error": {"ErrorCode": "105", "ErrorMessage": "..."}}`.

| ErrorCode | Meaning | OBLIX |
|---|---|---|
| 101 | invalid request (format, types) | returned to the client as it is |
| 102 | invalid parameter (PageSize, HotelCode count, ...) | returned to the client as it is |
| 105 | missing or wrong agent code / user name / password | authentication failed |
| 403 | this server's IP is not on Tourmind's allowlist | authentication failed |
| 201 | rate limit | supplier error |
| 202, 999 | Tourmind internal error | supplier error |

101 and 102 come back unchanged because the client has to fix its own request.

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotel codes per availability call | 200 | tourmindhotel_rate.py |
| Hotels per content page | 200 | documentation, checked live |
| Rate limit | not published; error 201 | documentation |

## Open questions

- Hotel IDs per HotelStaticList call (not documented).
- Whether Tourmind requires an IP allowlist for the production account (error 403).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-29 | Content by HotelIds and by country, availability, wrong password, PageSize 201, with the public test account | Content returned hotels; availability returned `Hotels: []`; 105 and 102 as documented. |
