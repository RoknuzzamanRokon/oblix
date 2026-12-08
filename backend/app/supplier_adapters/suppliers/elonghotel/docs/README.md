# eLong (Tongcheng-eLong open platform)

Everything OBLIX relies on about eLong's hotel API, and where each fact came from. The
code in the folder above follows this file. When a fact changes, update this file and
the code in the same change.

**Status:** built on 2026-12-07 from raw_content_create's eLong scripts and eLong's
documentation, listed in `BUILTIN_MODULES`, and tried live with real credentials through
OBLIX's HTTP client (see the Verification log).

Never save the user, app key or secret here: they belong in the dashboard (connection >
Credentials).

**The name:** `elonghotel` in OBLIX (slug), in cache-rate-supplier
(`elonghotel_rate.py`, its JSON folders) and in the database (`s_elonghotel_master`,
`r_elonghotel_hotel_list`; MySQL table names are case-sensitive on the server).
formatting_api and the raw content folder still write `eLonghotel`. OBLIX
slugs are lower case only (the dashboard turns `eLonghotel` into `elonghotel`), and
OBLIX lower-cases the supplier in client URLs, so `/connections/eLonghotel/...` reaches
this adapter too. For a few hours on 2026-12-07 the slug was `eLonghotel`: migration
0015 wrote it back in lower case.

## Sources

| What | Where |
|---|---|
| Signature, URL, content calls | `raw_content_create/supplier/eLonghotel/` (`get_city_information.py`, `get_hotel_id_follow_city_id.py`, `raw_data_collection_into_server.py`), working since 2026-12-06 |
| Protocol (signature, compression, IP whitelist, hosts) | [interface common protocol](https://open.elong.com/doc/info/cn-main-api_list-common_params) |
| Search flow | [realtime search mode](https://open.elong.com/doc/info/cn-main-branch-search) |
| availability | [hotel.detail](https://open.elong.com/doc/info/cn-api-search-hotel_detail) |
| content | [hotel.static.info](https://open.elong.com/doc/info/cn-api-search-hotelinfo) |
| Connection test | [hotel.static.city](https://open.elong.com/doc/info/cn-api-search-city) |
| Error codes | [error codes](https://open.elong.com/doc/info/cn-main-const-error_code) |
| Content fields used | `formatting_api/routes/hotelFormattingData.py` (`eLonghotel`) |

The documentation is in Chinese. formatting_api's own `fetch_eLonghotel_raw` signs with
an `Authorization: Elong APIKey=...` header and calls `/hotel/details`: neither is in
eLong's documentation (it follows EAN's scheme), and formatting_api has no eLong
credentials; OBLIX follows raw_content_create.

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Production (connection base URL) | `https://api.elong.com` | `api.elong.com` |
| Test | `https://api-test.elong.com` | `api-test.elong.com` |

Every method is the same path, `/rest`; the method name is a query parameter. Test and
production have separate accounts (test users start with `Agent`); a test user on the
production URL, or the other way round, fails.

### IP whitelist

Production lets in only IP addresses eLong has whitelisted for the account (a new one
works within 10 minutes; the test environment too). All of the account's addresses,
the OBLIX server's included, are whitelisted (user, 2026-12-07). `api.elong.com` and
`api-test.elong.com` have IPv4 addresses only (no AAAA record, 2026-12-07), so the
contract does not need `ipv4_only`.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`). No token: every call is signed on its own.
- Credentials per connection: `user`, `appkey`, `secret` (source: `ELONG_USER`,
  `ELONG_APPKEY`, `ELONG_SECRET`).
- Each call is `GET {base}/rest` with the query parameters `user`, `method`,
  `timestamp` (Unix seconds), `format=json`, `data` (the JSON string below, URL
  encoded) and `signature = md5(timestamp + md5(data + appkey) + secret)`, lower-case
  hex, over `data` before URL encoding. The app key and the secret never travel.
- **Compression is required**: without `Accept-Encoding` every call answers
  `A101010020` "请求必须携带压缩策略" (a Postman test, 2026-12-06). OBLIX sends `gzip`; eLong
  answers gzip.
- Wrong credentials: HTTP 200, `A101010011` (wrong signature, also for a wrong app key
  or secret, live 2026-12-07), `A101010010` (login failed), `A101010015` (wrong API
  key). A refused IP: `A101010012` / `A101010013`.
- The connection test asks `hotel.static.city` for one city: it proves the user, the
  app key, the secret and that the server's IP address is let in.

## Request format

`data` is `{"Version": ..., "Local": ..., "Request": {...}}`. The client sends that
object: `Request` in eLong's own shape (required), `Version` and `Local` optional
(OBLIX adds `1.62` and `en_US`). Any other key is refused before any call; OBLIX adds
the account, method, timestamp and signature.

- `Version`: eLong recommends 1.62 or later; raw_content_create sends 1.1. The version
  changes field meanings (for example `NumberOfAdults` is per room below 1.7, all rooms
  together from 1.7).
- `Local`: `en_US` or `zh_CN`. Room names have English twins (`NameEn`); rate plan names
  and meal texts stay Chinese with `en_US`.

| OBLIX operation | eLong method | Request | OBLIX adds | Refused without |
|---|---|---|---|---|
| `availability` | `hotel.detail`, or `hotel.crawl.detail` (connection setting) | `{"ArrivalDate", "DepartureDate", "HotelIds", ...}` | | `ArrivalDate`, `DepartureDate`, `HotelIds` |
| `content` | `hotel.static.info` | `{"HotelId"}` | `Options` "1,2,3,4,5,6" | `HotelId` |

### availability

```json
{
  "Request": {
    "ArrivalDate": "2026-12-20",
    "DepartureDate": "2026-12-21",
    "HotelIds": "61790171",
    "NumberOfAdults": 1,
    "PaymentType": "All",
    "Options": "2"
  }
}
```

- Dates are `yyyy-MM-dd`, the hotel's local date.
- `HotelIds` is one string. **Outside mainland China one hotel per call**; up to 10
  (comma separated) in mainland China. `H100999` with several hotels: send fewer
  (eLong: fewer than 3).
- `Options`: `2` room names and details; `4` leaves out rate plans not for sale; `12`
  each rate plan's cancellation / guarantee result (`PrepayResult`, `GuaranteeResult`);
  without it the rules arrays are empty.
- **Search method**, a connection setting (`search_method`, Settings in the dashboard):
  `hotel.detail` (default) for real guests' searches, or `hotel.crawl.detail` for a
  connection that pre-fetches (cache runs). eLong asks pre-fetching to use
  `hotel.crawl.detail`: the same request and answer, with its own rate limit, so cache calls
  do not use up the live search's. Content does not use the setting.
- Answer: `{"Code": "0", "Result": {"Count", "Hotels": [{"HotelId", "LowRate",
  "CurrencyCode", "Rooms": [{"RoomId", "Name", "NameEn", "RatePlans": [...]}]}]},
  "Guid"}`.
- Rate plan: `TotalRate` (the stay at `Member` prices, eLong's selling price; -1 = not
  for sale), `AverageRate`, `CurrencyCode`, `PaymentType` (`Prepay` / `SelfPay`),
  `Status` (false = not for sale; also every `NightlyRates[].Status` must be true),
  `NightlyRates[]` (`Member` selling price, `Cost` buying price), `RatePlanId`,
  `GoodsUniqId`, `Littlemajiaid` (needed to book), `meals`.
- **The board is in `meals.dayMealTable[]`** (`breakfastShare`, `lunchShare`,
  `dinnerShare` per day; a breakfast is on the morning after the night). `RatePlanName`
  and `NightlyRates[].BreakfastCount` do not tell it: on 2026-12-07 all 191 plans of
  The Westin Dhaka were named "不含早-预付" (no breakfast, prepaid) with BreakfastCount 0,
  while `meals` gave 64 of them breakfast. Some plans have empty `meals` (`{}`).
- One hotel answered about 465-490 KB (186-191 rate plans from several eLong
  sub-suppliers, the same room many times).

### content

```json
{ "Request": { "HotelId": "61790171" } }
```

- From Version 1.6 `Options` is required: 1 Detail, 2 Suppliers, 3 Rooms, 4 Images,
  5 TelList, 6 HotelTags / RoomTags. OBLIX asks for all when not sent.
- Answer: `{"Code": "0", "Result": {"Detail", "Suppliers", "Rooms", "Images", ...},
  "Guid"}` (about 380 KB for The Westin Dhaka). Parts without data are left out.
- An unknown hotel: `H011002|The hotel is illegal` (formatting_api's notes).
- Do not ask for a hotel whose `HotelStatus` in hotel.static.list is not valid.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel id is an example (The Westin Dhaka): take
real ones from `s_elonghotel_master` (`hotel_id`, itt_rokon_mapping2; 3,082,543 hotels
on 2026-12-08).

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/elonghotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"Request": {"ArrivalDate": "2026-12-20", "DepartureDate": "2026-12-21",
       "HotelIds": "61790171", "NumberOfAdults": 1, "PaymentType": "All", "Options": "2"}}'
```

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/elonghotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"Request": {"HotelId": "61790171"}}'
```

## Errors

eLong answers HTTP 200 for its own errors, code and reason in one string:
`{"Code": "H000005|入住日期不能为空", "Guid": ".."}`. `"0"` is success. Error answers are
not always labelled JSON (Postman showed one as HTML), so OBLIX reads the body as JSON
whatever its content type.

| eLong answer | OBLIX |
|---|---|
| `A101010010` login failed, `A101010011` wrong signature, `A101010015` wrong API key | authentication failed: user, app key or secret |
| `A101010012` IP not bound, `A101010013` access restricted | authentication failed: the server's IP address is not whitelisted |
| `A201010001` calls too frequent | rate limit (429), retryable |
| `H100999` search error, `A204010001` timeout or system error, `A203010201` timeout, `A101010014` eLong's Redis down | supplier error 503, retryable (eLong: retry 1-2 times, not more) |
| `H100999` "... HotelIds:<id>Hotel information is empty!": eLong has no data for the hotel, the same answer every time (11965081, 2026-12-08, `HotelStatus` 0 in the hotel list) | returned to the client as it is: no rates, not retryable |
| `H000005` / `H000006` (no or bad date), `H011002` (unknown hotel), any other code | returned to the client as it is |
| HTTP 401 / 403 | authentication failed |
| HTTP 429 / other | rate limit / supplier error with the status |
| A body that is not JSON | supplier error "eLong did not return JSON" |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotels per hotel.detail | 1 outside mainland China, 10 in mainland China | hotel.detail docs |
| Answer size | about 465-490 KB for one hotel, 380 KB content; OBLIX refuses over 30 MB | live 2026-12-07 |
| Time | 3.8-4.7 s for one hotel, 0.4 s content | live 2026-12-07 |
| Calls per second | not published; `A201010001` when too frequent | error codes |
| hotel.static.list / city page size | tested up to 20,000 (docs say 200) | raw_content_create |

## Open questions

- eLong's rate limit per method and account.
- Whether some of the account's rates are price-limited (`isPriceLimittedProduct`,
  `PriceLimitedType`): such a plan must be sold at `TotalRate`. None were on
  2026-12-07.
- Whether hotels in mainland China answer RMB rather than USD.
- formatting_api reads `Result.Review`; with Version 1.62 and Options 1-6 the answer had
  no `Review` (2026-12-07). Whether Version 1.1 without Options gives it.
- Whether eLong refuses good credentials now and then (as Travelrobot's GE0001 does):
  not seen so far.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-12-07 | hotel.detail with raw_content_create's production account from a PC (Python requests): The Westin Dhaka 61790171, 2026-12-20 to 12-21, 2 adults, Version 1.62, Options 2 | Code 0, 4.7 s, gzip, 465 KB: 16 rooms, 191 rate plans, all Prepay, USD, Status true; Member 236.26 / Cost 225.60 for the cheapest. Board only in `meals` |
| 2026-12-07 | The adapter through OBLIX's HTTP client (SupplierHttpClient), same account: connection test, availability (same hotel, 1 adult), content, connection test with a wrong secret | connection test ok (1.7 s); availability Code 0, 3.8 s, 186 rate plans (lowest no meals 236.68 USD, breakfast 223.53 USD); content Code 0, 0.4 s, Detail / Suppliers / Images / Rooms; wrong secret: SUPPLIER_AUTH_FAILED, `A101010011` |
| 2026-12-08 | hotel.crawl.detail and hotel.detail for The Westin Dhaka, same account; hotel.crawl.detail through cache-rate-supplier's get_min_rates, 48 BD hotels at 8 workers and 64 AE hotels at 16 | both Code 0, the same answer (212 / 228 rate plans, ~0.5 MB, ~4.5 s). crawl at 8 workers ~219 calls/min, no errors; at 16 `A201010001` on ~20% of calls, ~331/min after retries: the same limit as hotel.detail |
