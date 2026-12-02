# Hotelbeds

Everything OBLIX relies on about Hotelbeds, and where each fact came from. The code in the
folder above follows this file. When a fact changes, update this file and the code in the
same change.

**Status:** checked against the Hotelbeds documentation on 2026-11-29 and listed in
`BUILTIN_MODULES`, so the app loads it. Not yet tried against the sandbox.

Never save API keys or secrets here: they belong in the dashboard (connection >
Credentials).

## Documentation

| Topic | Link |
|---|---|
| Hotels documentation (start here) | https://developer.hotelbeds.com/documentation/hotels |
| Getting started: authentication, test quota | https://developer.hotelbeds.com/documentation/getting-started/ |
| Booking API reference | https://developer.hotelbeds.com/documentation/hotels/booking-api/api-reference/ |
| Content API reference | https://developer.hotelbeds.com/documentation/hotels/content-api/api-reference/ |
| How to use the Content API | https://developer.hotelbeds.com/documentation/hotels/content-api/how-use-content-api/ |
| Content API best practices | https://developer.hotelbeds.com/documentation/hotels/content-api/best-pracices/ |
| Certification process | https://developer.hotelbeds.com/documentation/hotels/knowledge-base/certification-process/ |
| Postman collection | https://app.getpostman.com/run-collection/ee77427a8216d813dca8 |
| API status (Pingdom) | http://stats.pingdom.com/lxdqh5mwxj3w |

The API reference pages load their content with JavaScript. The OpenAPI files behind them
are saved in this folder, as downloaded on 2026-11-29:

| File | Source |
|---|---|
| `openapi-booking-api-1.0.yaml` | https://d2gsjv9lq0esbh.cloudfront.net/open-api-documentation/OpenAPI-Hotel-BookingAPI-3.0.yaml |
| `openapi-content-api-1.0.yaml` | https://d2gsjv9lq0esbh.cloudfront.net/open-api-documentation/OpenAPI-Hotel-ContentAPI-3.0.yaml |

## Environments

| OBLIX environment | Hotelbeds environment | Base URL | Allowed host | Source |
|---|---|---|---|---|
| sandbox | Test | `https://api.test.hotelbeds.com` | `api.test.hotelbeds.com` | Getting started, OpenAPI `servers` |
| production | Live | not in the docs; comes with live keys | | |

The test servers are the same as production, but bookings there are not real. Card
payment uses a separate host (`api-secure.test.hotelbeds.com`); OBLIX does not use it yet.

## Authentication

- OBLIX auth type: `custom` (the adapter signs each request itself, `../auth.py`).
- Credentials per connection: `api_key`, `secret`.
- Headers on every request:
  - `Api-key: <api_key>`
  - `X-Signature: <hex SHA-256 of api_key + secret + Unix time in seconds>`
  - `Accept: application/json` and `Accept-Encoding: gzip` (required by the reference)
- One Hotels API key covers the Booking API and the Content API. Activities and
  Transfers have their own keys.
- The signature depends on the clock: a wrong server clock gives 401 "Request signature
  verification failed".
- IP whitelisting: the OBLIX server's outbound IP is whitelisted with Hotelbeds (team,
  2026-11-29). Calls from any other machine, such as a developer laptop, come from a
  different IP.

## Operation mapping

| OBLIX operation | Hotelbeds operation | Method and path | Client sends | Code |
|---|---|---|---|---|
| `availability` | Booking API, Hotel availability | `POST /hotel-api/1.0/hotels` | the Hotelbeds JSON body | `../operations/availability.py` |
| `content` | Content API, Hotel details | `GET /hotel-content-api/1.0/hotels/{hotelCodes}/details` | `hotelCodes` plus query parameters | `../operations/content.py` |
| connection test | Content API, Languages (one row) | `GET /hotel-content-api/1.0/types/languages?from=1&to=1` | nothing | `../adapter.py` |

Clients send and receive the Hotelbeds format; OBLIX does not translate it. A response
that is not JSON is an error.

### availability: search by hotel code

Required: `stay`, `occupancies`. Up to 2,000 hotel codes in `hotels.hotel`.

```json
{
  "stay": { "checkIn": "2027-06-15", "checkOut": "2027-06-16" },
  "occupancies": [{ "rooms": 1, "adults": 2, "children": 0 }],
  "hotels": { "hotel": [1067, 1070] }
}
```

### content: hotel details

```json
{ "hotelCodes": [1067, 1070], "language": "ENG", "useSecondaryLanguage": false }
```

- `hotelCodes` goes into the path as `1067,1070`. A list or the string `"1067,1070"`
  both work; anything that is not digits is rejected.
- `language` (default English) and `useSecondaryLanguage` (fall back to English) become
  query parameters.
- The documentation gives no limit on codes per request.

**Hotelbeds rule:** content must not be fetched in real time. Download it in batches,
store it, and refresh it daily with `lastUpdateTime` (How to use the Content API). Client
apps should call `content` from a batch job, not for every search.

## Limits and quotas

| Limit | Value | Source |
|---|---|---|
| Test key quota | 50 requests a day, every call counts (connection test too) | Getting started |
| Quota exceeded | 403 `{"error": "Quota exceeded"}`; OBLIX reports it as a supplier error, not an auth failure | Content API reference |
| Rate limit | 429; OBLIX reports it as a supplier error | API reference |
| Production QPS | 4 requests a second | How to use the Content API |
| Hotel list page size | up to 1,000 hotels (`from` / `to`) | How to use the Content API |
| Response size | OBLIX rejects supplier responses over 30 MB (`supplier_max_response_bytes`) | OBLIX |

Better quotas come after certification (dashboard profile progression).

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_hotelbeds_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/hotelbeds/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"stay": {"checkIn": "2027-06-15", "checkOut": "2027-06-16"},
       "occupancies": [{"rooms": 1, "adults": 2, "children": 0}],
       "hotels": {"hotel": [1067, 1070]}}'
```

- Up to 2,000 hotel codes per search.
- A test key has 50 requests a day; every call counts.

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/hotelbeds/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"hotelCodes": [1067, 1070], "language": "ENG"}'
```

- OBLIX sends it to Hotelbeds as a GET; `hotelCodes` goes into the path.
- Hotelbeds asks that content is downloaded in batches and stored, not fetched for every search.

## Errors

| Status | Meaning | OBLIX reports |
|---|---|---|
| 400 | `INVALID_REQUEST` / `INVALID_DATA` (also "hotel codes ... inactive": no rates for those hotels) | supplier error, status 400, with Hotelbeds' `error.code` and `error.message` |
| 401 | missing header or bad signature | supplier authentication failed |
| 403 | key not allowed for this API, or quota exceeded | auth failed, or "quota used up" |
| 429 | rate limit | supplier error, status 429 |
| 500 | `SYSTEM_ERROR` / `PRODUCT_ERROR` / `CONFIGURATION_ERROR` | supplier error, status 500 |
| 503, 504 | overload or timeout | retried for availability and content when the connection allows retries |

OBLIX never passes the whole Hotelbeds error body to the client. An error carries the
status, Hotelbeds' `error.code` (`details.supplier_code`) and at most 300 characters of
`error.message` (`details.supplier_message`, credentials masked). For 401
and 403 it matches Hotelbeds' fixed texts ("Request signature verification failed",
"Authorization field missing", "Access to this API has been disallowed") and returns its
own explanation of each (`../request.py`).

## Open questions

- Live base URL: comes with the live (certified) keys.
- Is there a limit on hotel codes per hotel details request?

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-29 | Auth, base URL, availability and hotel details against Getting started and the OpenAPI files | Matches the code. No status operation exists, so the connection test uses the language list. |
