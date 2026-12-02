# EAN (Expedia Rapid)

Everything OBLIX relies on about EAN, Expedia Group's Rapid API v3, and where each fact
came from. The code in the folder above follows this file. When a fact changes, update
this file and the code in the same change.

**Status:** built on 2026-11-29 from two integrations that already work against Rapid,
and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the API key or secret here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/ean_rate.py` (`build_headers`, `build_params`, `fetch_availability`) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_ean_raw`) |
| Error format, test host | live calls with made-up credentials, 2026-11-29 |
| Documentation | https://developers.expediagroup.com/rapid (Shopping, Content) |

## Environments

| OBLIX environment | Base URL | Allowed host |
|---|---|---|
| production | `https://api.ean.com` | `api.ean.com` |
| sandbox | `https://test.ean.com` (Rapid test environment) | `test.ean.com` |

formatting_api reads the base URL from `EAN_BASE_URL`; cache-rate-supplier uses
`https://api.ean.com`.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `api_key`, `secret` (sources: `EAN_API_KEY`,
  `EAN_API_SECRET`).
- Header on every call:
  `Authorization: EAN APIKey=<api_key>,Signature=<hex SHA-512 of api_key + secret + ts>,timestamp=<ts>`,
  with `ts` the Unix time in seconds. A wrong server clock breaks the signature.
- OBLIX's HTTP client sends `User-Agent: OBLIX/0.1`, which Rapid requires.

## Operation mapping

Both are GETs. The client's payload becomes the query string; a list repeats the
parameter (`property_id=1&property_id=2`).

| OBLIX operation | Rapid endpoint | Path | Code |
|---|---|---|---|
| `availability` | Shopping: property availability | `GET /v3/properties/availability` | `../operations/availability.py` |
| `content` | Content: property content | `GET /v3/properties/content` | `../operations/content.py` |
| connection test | content of property 1 | `GET /v3/properties/content` | `../adapter.py` |

### availability

```json
{
  "checkin": "2027-01-15",
  "checkout": "2027-01-16",
  "occupancy": "2",
  "currency": "USD",
  "country_code": "BD",
  "language": "en-US",
  "sales_channel": "website",
  "sales_environment": "hotel_only",
  "supply_source": "expedia",
  "rate_plan_count": 10,
  "property_id": ["1234", "5678"]
}
```

- Up to 250 `property_id`; 250 take about 1.5 seconds.
- `rate_plan_count`: with 1, a hotel gets either room-only or breakfast rates; with 10
  most hotels get both (cache-rate-supplier's measurement).
- Answer: Rapid's JSON list of properties (`property_id`, `rooms[].rates[]` with
  `status`, `occupancy_pricing`, `amenities`), as it is.

### content

```json
{ "property_id": ["1234"] }
```

- `language` (`en-US`) and `supply_source` (`expedia`) are added when not sent.
- Answer: Rapid's JSON keyed by property id; an unknown property gives `{}`.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_ean_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/ean/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"checkin": "2027-01-15", "checkout": "2027-01-16", "occupancy": "2",
       "currency": "USD", "country_code": "BD", "language": "en-US",
       "sales_channel": "website", "sales_environment": "hotel_only",
       "supply_source": "expedia", "rate_plan_count": 10,
       "property_id": ["1234", "5678"]}'
```

- OBLIX sends it to Rapid as a GET query string; a list repeats the parameter.
- Up to 250 `property_id`.

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/ean/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"property_id": ["1234"]}'
```

## Errors

| Rapid answer | OBLIX reports |
|---|---|
| 401 `request_unauthenticated` | "EAN rejected the API key or signature" (key, secret, clock) |
| 403 `request_forbidden` | the key may not use this endpoint |
| 429 | supplier error, rate limit |
| other 4xx / 5xx | supplier error with the status code |

Rapid's error bodies repeat the API key in `fields`. OBLIX never passes the body on: an
error carries only Rapid's `type` (`details.supplier_code`) and `message`
(`details.supplier_message`, at most 300 characters, credentials masked).

## Limits

| Limit | Value | Source |
|---|---|---|
| property_id per availability call | 250 | ean_rate.py |
| Request rate | about 6.6 a second used; 10 a second gave no 429 | ean_rate.py |

## Open questions

- Rapid asks shopping calls to carry the traveller's IP in `Customer-Ip` (and
  recommends `Customer-Session-Id`). OBLIX does not pass client headers on, and
  cache-rate-supplier works without them; needed before live B2C use.
- What availability answers when no property has rooms (an empty list or 404).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-29 | Both endpoints on api.ean.com and test.ean.com with a made-up key | 401 `request_unauthenticated` on both hosts, as the code expects |
