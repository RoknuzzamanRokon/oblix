# RateHawk

Everything OBLIX relies on about RateHawk (Emerging Travel Group's B2B API v3), and where
each fact came from. The code in the folder above follows this file. When a fact changes,
update this file and the code in the same change.

**Status:** built on 2026-11-29 from two integrations that already work against RateHawk,
and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the key ID or API key here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/ratehawkhotel_rate.py` (`fetch_hotels`) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_ratehawk_raw`) |
| Hosts, error body, `debug` block | live calls without valid credentials, 2026-11-29 |

RateHawk documentation links: _to add_.

## Environments and hosts

| Host | Used by | Notes |
|---|---|---|
| `api.worldota.net` | formatting_api (content) | Recommended connection base URL: `https://api.worldota.net` |
| `api.ratehawk.com` | cache-rate-supplier (search) | Serves the same API: every endpoint answers the same way on both |

Both operations use the connection's base URL. Add the host you choose to the supplier's
allowed hosts (or both).

## Authentication

- OBLIX auth type: `basic` (built in; no RateHawk code touches the credentials).
- Credentials per connection: `username` = key ID, `password` = API key.
- **The two sources use different accounts** (checked 2026-11-29): cache-rate-supplier
  sends `RATEHAWK_USERNAME` / `RATEHAWK_PASSWORD`, formatting_api sends a ready-made
  `RATEHAWK_AUTHORIZATION`, which is base64 of `key_id:api_key` for another key. One
  OBLIX connection holds one key, so it has to be allowed to use both endpoints. The
  connection test checks exactly that.
- To get key ID and API key from `RATEHAWK_AUTHORIZATION`: `echo '<value>' | base64 -d`
  prints `key_id:api_key`.

## Operation mapping

| OBLIX operation | RateHawk endpoint | Method and path | Client sends | Code |
|---|---|---|---|---|
| `availability` | Search by hotel IDs (SERP hotels) | `POST /api/b2b/v3/search/serp/hotels/` | the RateHawk body | `../operations/availability.py` |
| `content` | Hotel information | `POST /api/b2b/v3/hotel/info/` | `{"id": "...", "language": "en"}` | `../operations/content.py` |
| connection test | Overview (endpoints this key may use) | `GET /api/b2b/v3/overview/` | nothing | `../adapter.py` |

### availability

```json
{
  "checkin": "2027-01-15",
  "checkout": "2027-01-17",
  "residency": "AE",
  "currency": "USD",
  "language": "en",
  "guests": [{ "adults": 2 }],
  "timeout": 20,
  "ids": ["hotel_one", "hotel_two"]
}
```

- Up to 300 `ids`; 301 gives HTTP 400.
- `timeout` is how long RateHawk waits for its own suppliers. Keep it below the
  connection timeout (default 30 s). cache-rate-supplier uses 30 with a 60 s timeout, and
  one search takes about 25 s.
- Answer: `data.hotels[]`, each with `id` and `rates[]` (`meal`, `room_name`,
  `payment_options.payment_types[].show_amount` / `show_currency_code`).

### content

```json
{ "id": "test_hotel", "language": "en" }
```

- `id` (or `hid`) is required; OBLIX rejects the call before sending it otherwise.
- Unknown hotel: `{"status": "error", "error": "hotel_not_found"}`, returned as it is.

### What OBLIX changes in the answer

RateHawk adds a `debug` block to every answer: the request echoed back, the RateHawk key
ID and the caller's IP address (OBLIX's server). OBLIX removes it; everything else comes
back unchanged.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_ratehawkhotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/ratehawkhotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"checkin": "2027-01-15", "checkout": "2027-01-17", "residency": "AE",
       "currency": "USD", "language": "en", "guests": [{"adults": 2}],
       "timeout": 20, "ids": ["hotel_one", "hotel_two"]}'
```

- Up to 300 `ids`.
- Keep `timeout` below the connection timeout; one search takes about 25 s.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/ratehawkhotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"id": "test_hotel", "language": "en"}'
```

## Errors

| RateHawk answer | OBLIX reports |
|---|---|
| 401 `"error": "incorrect_credentials"` | "RateHawk rejected the key ID and API key." |
| 403 | refused access: key not allowed this endpoint, or IP not allowed |
| 429 | supplier error, rate limit |
| other 4xx / 5xx | supplier error with the status code |
| 200 with `"status": "error"` | returned to the client as it is |

## Limits

| Limit | Value | Source |
|---|---|---|
| Search requests | 150 a minute (cache-rate-supplier keeps to about 133) | ratehawkhotel_rate.py |
| Hotel ids per search | 300 | ratehawkhotel_rate.py |
| Response size | OBLIX rejects supplier responses over 30 MB (`SUPPLIER_RESPONSE_TOO_LARGE`). Some searches of 300 hotels pass it (TRI001, Chengdu, Dec 2026): cache-rate-supplier then asks for each half of the batch | OBLIX |

## Open questions

- Official documentation links, and the limits for hotel info.
- Which key the OBLIX connection should hold, and whether it may use both endpoints
  (the connection test tells).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-29 | Both hosts, three endpoints, no or wrong credentials | Same 401 JSON on both hosts; `"error": "incorrect_credentials"` with wrong Basic credentials. |
