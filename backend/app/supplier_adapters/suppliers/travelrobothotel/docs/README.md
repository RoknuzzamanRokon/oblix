# Travelrobot (Booking Agora API)

Everything OBLIX relies on about Travelrobot's Booking Agora API, and where each fact came
from. The code in the folder above follows this file. When a fact changes, update this
file and the code in the same change.

**Status:** built on 2026-11-30 from two integrations that already work against
Travelrobot, and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real
credentials.

Never save the credentials here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/travelrobothotel_rate.py` (`create_token`, `fetch_hotels`), `RUN_RATES.md` (IP whitelist, IPv4, timings) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`get_travelrobothotel_token`, `fetch_travelrobothotel_raw`) |
| Error format, routes | live calls with made-up credentials, 2026-11-30 |

No public documentation was found for the Booking Agora API (search 2026-11-30); the
facts here come from the sources and the live calls.
`raw_content_create/supplier/travelrobot/insert_api_data_to_db.py` uses another API
(`static.travelchain.online`, its own credentials) for hotel lists; OBLIX does not use it.

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Live (connection base URL) | `https://api.bookingagora.com` | `api.bookingagora.com` |
| Sandbox (formatting_api's content) | `http://sandbox.kplus.com.tr/kplus` | not usable: OBLIX asks for https |

Every path starts with `/v0/`, so the base URL is the host only. The API is a WCF
service: an unknown method answers an HTML "Service" page.

### IP whitelist, IPv4 only

The API is behind Cloudflare and lets in only IP addresses Travelrobot has whitelisted:
any other answers HTTP 403 "Unauthorised access!". cache-rate-supplier found that
Travelrobot whitelisted the server's IPv4 address, while the server also has an IPv6
address, which connections prefer, and over IPv6 every request was refused (2026-11-15).

So the contract sets `ipv4_only`: OBLIX resolves and connects to this supplier over IPv4
only (`SupplierHttpClient(ipv4_only=True)`, from the executor and the connection test).
**Travelrobot must whitelist the OBLIX server's IPv4 address.** A 403 is reported as an
authentication failure that says so.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `channel_code`, `channel_password` (source:
  `TRAVELROBOTHOTEL_CHANNEL_CODE`, `TRAVELROBOTHOTEL_CHANNEL_PASSWORD`).
- `POST /v0/General.svc/Rest/Json/CreateTokenV2` with `{"channelCredential":
  {"ChannelCode", "ChannelPassword"}}` answers `Result.TokenCode`.
- The token travels **inside the body** of every other call, not in a header:
  SearchHotel `filter.Token.TokenCode`, GetHotelDetails `request.TokenCode`.
- A token is valid 120 minutes. OBLIX keeps it in memory 90 minutes per connection and
  credentials, as cache-rate-supplier does, and asks a new one sooner when a call
  answers `GE0002` "Invalid token code" (one retry; cache-rate-supplier saw GE0002 once
  for a good token too).
- Wrong credentials: HTTP 200, `HasError` true, `GE0001` "Unauthorised access".
  **Travelrobot also answers GE0001 now and then for credentials that work**: on
  2026-12-05 one connection had 18 GE0001 among 4,586 searches, each one between
  successful searches with the same credentials, in the hours Travelrobot also answered
  503, 520 and timeouts (cache-rate-supplier tries a refused token request 3 times for
  this reason). So OBLIX reports GE0001 as an authentication failure only when it has
  not issued a token for these credentials in the last 120 minutes (the token's
  lifetime); otherwise as a retryable supplier error, and the cached token stays for
  the next call. OBLIX does not wait and ask again itself: a search can already take
  90 s, then a new token and a second search.
- The connection test asks a new token; it runs no search. It also proves the IP
  address is let in.

## Request format

Each method takes one JSON object under one name. The client sends exactly that object,
in Travelrobot's own shape, **without the token**; OBLIX adds the token and the defaults
below when they are not sent. A client-sent `Token` / `TokenCode`, another top-level
key, or a body without the object is refused before any call.

| OBLIX operation | Travelrobot | Path | Body | OBLIX adds |
|---|---|---|---|---|
| `availability` | SearchHotel | `/v0/Hotel.svc/Rest/Json/SearchHotel` | `{"filter": {...}}` | `filter.Token`; `AdvancedOptions.Hotel` (`OnRequest` "true", `IsAsync` "false", `IsForCms` "false"), `ShowMultipleRate` "true", `Markup` (0, 0, "USD") |
| `content` | GetHotelDetails | `/v0/Hotel.svc/Rest/Json/GetHotelDetails` | `{"request": {...}}` | `request.TokenCode` |

### availability

```json
{
  "filter": {
    "Hotels": [{ "HotelCode": "1234" }, { "HotelCode": "5678" }],
    "CheckInDate": "15.01.2027",
    "CheckOutDate": "16.01.2027",
    "NationalityCode": "IQ",
    "Rooms": [{ "Paxes": [{ "Count": 2, "PaxType": 0 }] }]
  }
}
```

- Dates are `dd.MM.yyyy`: `2027-01-15` answers `GE0021` "Invalid date" (also a past
  date).
- `Rooms[].Paxes`: `PaxType` 0 is an adult (cache-rate-supplier: one room, 2 adults).
- At most **100 hotels** per search (`GE0006` "Max. Hotel Count :100"). Unknown codes
  next to known ones are left out; only unknown codes answer `GE0006` "Invalid
  data(Hotels)".
- `ShowMultipleRate` "true": with "false" Travelrobot gives only the cheapest alternative
  of each hotel (17 of 33 hotels lost RO or BB, test 2026-11-12).
- One search takes **11 to 20 s** whatever its size (up to 61 s with 12 at the same
  time), and 100 hotels answered **about 10 MB** (OBLIX accepts up to 30 MB,
  `supplier_max_response_bytes`). Set the connection's timeout to 90 s, and send fewer
  hotels when an answer is refused as too large.
- Answer: `{"HasError": false, "Result": {"Hotels": [{"Hotel": {"HotelCode"}, "Rooms":
  [{"RoomAlternatives": [{"BoardCode", "RoomName", "TotalAmount", "CurrencyCode"}]}]}]}}`.
  Board codes `RO`, `BB`; `TotalAmount` = BaseAmount + TaxAmount.
- Which field sets the answer's currency is not known: cache-rate-supplier sends only
  `Markup.CurrencyCode` "USD" and gets USD.

### content

```json
{ "request": { "ProductCode": "1234" } }
```

- One hotel per call. formatting_api counts an answer without `Result` as "no data
  found".

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_travelrobothotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/travelrobothotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"filter": {"Hotels": [{"HotelCode": "1234"}, {"HotelCode": "5678"}],
       "CheckInDate": "15.01.2027", "CheckOutDate": "16.01.2027",
       "NationalityCode": "IQ", "Rooms": [{"Paxes": [{"Count": 2, "PaxType": 0}]}]}}'
```

- Dates are `dd.MM.yyyy`: `2027-01-15` answers `GE0021`.
- At most 100 hotels per search.
- 100 hotels answer about 10 MB (OBLIX's limit is 30 MB): when OBLIX answers
  `SUPPLIER_RESPONSE_TOO_LARGE`, send fewer hotels.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/travelrobothotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"request": {"ProductCode": "1234"}}'
```

## Errors

Travelrobot answers HTTP 200 for its own errors: `{"HasError": true, "ErrorCode",
"ErrorMessage", "ErrorType", "Result": null}`.

| Travelrobot answer | OBLIX |
|---|---|
| Token: `GE0001` "Unauthorised access" | authentication failed: channel code or password; a retryable supplier error when the same credentials got a token in the last 120 minutes |
| Token: another error, or no token | supplier error "Travelrobot token request failed: <code>: <message>" |
| HTTP 403 "Unauthorised access!" (Cloudflare) | authentication failed: the OBLIX server's IPv4 address is not whitelisted |
| `GE0002` "Invalid token code" | a new token and one retry; refused again: authentication failed |
| `GE0006`, `GE0021`, any other error | returned to the client as it is |
| HTTP 429 / other (e.g. 503 "The service is unavailable.", seen once for GetHotelDetails) | rate limit / supplier error with the status |
| HTTP 520 (Cloudflare: Travelrobot's server sent an empty or broken answer), seen 2026-12-05 | supplier error with the status, retryable (as 521-524) |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotels per search | 100 (API maximum) | travelrobothotel_rate.py |
| Searches at the same time | 8 used; 4 gave 12 a minute, 8: 17, 12: 22, 16: 38; no errors | travelrobothotel_rate.py, RUN_RATES.md |
| Token | valid 120 minutes, kept 90 | travelrobothotel_rate.py |
| Answer size | OBLIX refuses answers over 30 MB; 100 hotels answered about 10 MB | OBLIX settings, travelrobothotel_rate.py |

## Open questions

- Which field sets the answer's currency (`Markup.CurrencyCode`, the channel, or
  another field).
- Whether the 10 MB of a 100-hotel search is measured compressed or not: OBLIX counts
  the uncompressed answer.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | CreateTokenV2, SearchHotel and GetHotelDetails on api.bookingagora.com over IPv4, made-up credentials / token | token: HTTP 200 `GE0001` "Unauthorised access"; both methods: HTTP 200 `GE0002` "Invalid token code" (GetHotelDetails answered 503 "The service is unavailable." once, then GE0002); an unknown method: an HTML WCF "Service" page. The machine used was let in (no 403) |
| 2026-11-30 | Both operations and the connection test through the adapter and OBLIX's HTTP client with `ipv4_only`, made-up credentials | authentication failed: channel code or password, as expected. A made-up cached token on GetHotelDetails: GE0002, one new token asked (refused, GE0001), 2 calls |
| 2026-12-05 | First live day through OBLIX (client TRA001, cache-rate-supplier), `client_request_logs` | 4,586 searches answered; 18 SUPPLIER_AUTH_FAILED (GE0001, 26-104 s each, between successful searches), 20 HTTP 503, 1 HTTP 520, 9 timeouts at 90 s, 2 answers over 30 MB. cache-rate-supplier stops its run on SUPPLIER_AUTH_FAILED |
