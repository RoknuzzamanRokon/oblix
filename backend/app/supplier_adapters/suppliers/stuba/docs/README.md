# Stuba (through TravelgateX)

Everything OBLIX relies on about reaching Stuba through TravelgateX's Hotel-X GraphQL API,
and where each fact came from. The code in the folder above follows this file. When a
fact changes, update this file and the code in the same change.

**Status:** built on 2026-11-30 from two integrations that already work against
TravelgateX, and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with a real key.

Never save the API key here: it belongs in the dashboard (connection > Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/stuba_rate.py` (`fetch_options`, `QUERY`) |
| Content | `raw_content_create/supplier/tgx_gtr/stuba/raw_file_collection.py` (`fetch_hotels`); formatting_api has no Stuba content function |
| Option, room, price and cancel-policy fields | TravelgateX API reference: https://docs.travelgate.com/api/types/objects/hotel-option-search (and `room`, `room-price`, `price`, `cancel-policy`, `cancel-penalty`, `occupancy`, `pax`, `hotel-search`, `warning`), read 2026-11-30 |
| Search documentation | https://docs.travelgate.com/docs/apis/for-buyers/hotel-x-pull-buyers-api/booking-flow/search |
| Error format | live calls with a made-up key, 2026-11-30 |

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Search (connection base URL) | `https://api-shopping.travelgate.com` + `/graphql` | `api-shopping.travelgate.com` |
| Content (fixed in the adapter) | `https://api.travelgatex.com/` | `api.travelgatex.com` |

Content goes to another host than searches, as in the sources, so **both hosts must be
allowed**. Content's URL is the operation's own default base URL; a connection can still
override it.

## Authentication and settings

- OBLIX auth type: `custom` (`../auth.py`).
- Credential per connection: `api_key` (source: `TRAVELGETGTR_API_KEY`, spelled so),
  sent as `Authorization: Apikey <key>` with `TGX-Content-Type: graphqlx/json`.
- The key alone does not pick the supplier. Every request names:

  | Setting | Meaning | Default (cache-rate-supplier) |
  |---|---|---|
  | `access` | Stuba's access in TravelgateX | `32093` |
  | `client` | the TravelgateX client (search settings) | `globaltravel` |
  | `context` | Stuba's supplier code (search settings) | `RXML` |

  They are not secret: set them in the dashboard (connection > Authentication, auth
  config) only when they differ from the defaults.
- formatting_api's Hotelston content uses another key (`TRAVELGATE_X_API_KEY`) and access
  29887; that is not Stuba.

## Request format

**OBLIX owns the GraphQL query of each operation; the client sends only the GraphQL
variables**, in TravelgateX's own shape. So a client cannot send another query or a
mutation (a booking) with the connection's key, nor reach another access. OBLIX sets
`access`, `client` and `context`, and refuses them from the client.

| OBLIX operation | Hotel-X | Client sends | OBLIX adds |
|---|---|---|---|
| `availability` | `hotelX.search` | `criteriaSearch` (required), `settings`, `filterSearch` | `settings.client`, `settings.context`; `testMode` false and `timeout` 25000 when not sent; `filterSearch.access` |
| `content` | `hotelX.hotels` | `criteriaHotels`, `language`, `token` | `criteriaHotels.access`; `language` "en" and `token` "" when not sent |
| connection test | `hotelX.hotels` `count` for hotel code `0` | | |

### availability

```json
{
  "criteriaSearch": {
    "checkIn": "2027-01-15",
    "checkOut": "2027-01-16",
    "occupancies": [{ "paxes": [{ "age": 30 }, { "age": 30 }] }],
    "hotels": ["12345", "67890"],
    "currency": "SGD",
    "markets": ["ES"],
    "language": "en",
    "nationality": "SG"
  }
}
```

- 100 hotels per search. Bigger searches answer fewer hotels (1000 in one: 375 with
  rates; as 10 x 100: 589). One search takes 10 to 12 s.
- The query asks, per option: `id`, `supplierCode`, `accessCode`, `market`, `hotelCode`,
  `hotelCodeSupplier`, `hotelName`, `boardCode`, `boardCodeSupplier`, `paymentType`,
  `status`, `rateRules`, `remarks`, `occupancies`, `rooms` (with `roomPrice`), `price`
  (`currency binding net gross`), `cancelPolicy` (with `cancelPenalties`), plus the
  search's `context`, `errors` and `warnings`. Every field was checked against
  TravelgateX's API reference. cache-rate-supplier asks fewer fields: the full example
  query answers about 8 times more bytes.
- Board codes in cache-rate-supplier: `1000041` room only, `1` bed and breakfast. Only
  options with `status` `OK` are bookable.
- Answer: `{"data": {"hotelX": {"search": {"context", "errors", "warnings", "options"}}}}`.

### content

```json
{ "criteriaHotels": { "hotelCodes": ["12345"] } }
```

- Without `hotelCodes` TravelgateX pages through every hotel of the access: send the
  answer's `token` back as `token` for the next page. The last page has no token.
- The query is the one raw_content_create downloads Stuba's content with (hotel data,
  check-in / check-out, location, contact, descriptions, medias, amenities).
- Answer: `{"data": {"hotelX": {"hotels": {"token", "count", "edges": [{"node":
  {"createdAt", "updatedAt", "hotelData"}}]}}}}`.

## Errors

| TravelgateX answer | OBLIX |
|---|---|
| HTTP 401 `Unauthorized` (search host, text) or `{"errors": [{"message": "Authorization not allowed"}]}` (content host) | authentication failed: the API key |
| `search.errors` with `ACCESS_ERROR` ("No valid accesses found") | authentication failed: the key may not use that access |
| `search.errors` with another code (e.g. `ALL_PROCESSES_FAILED`: Stuba overloaded, or no hotel code known) | returned to the client as it is; cache-rate-supplier retries it |
| HTTP 200 with top-level GraphQL `errors` (the variables were refused) | returned to the client as it is |
| HTTP 429 / other | rate limit / supplier error with the status |

The connection test fails on any top-level GraphQL error and shows its message.

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotels per search | 100 used (see above) | stuba_rate.py |
| Searches at the same time | 4 used; 8 gave 42 a minute; 16 about 20% fewer hotels; 32 `ALL_PROCESSES_FAILED` | stuba_rate.py, RUN_RATES.md |
| Answer size | OBLIX refuses answers over 10 MB (`supplier_max_response_bytes`) | OBLIX settings |

## Open questions

- Whether `api.travelgatex.com/graphql` serves content the same as `/` (both answered
  401 to a made-up key).
- Whether the shopping host should also serve content, so one host would do.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | A search on api-shopping.travelgate.com/graphql and a hotels query on api.travelgatex.com, made-up key | 401: `Unauthorized` (text) on the search host, `{"data": null, "errors": [{"message": "Authorization not allowed"}]}` on the content host. The key is checked before the query, so a query cannot be validated without a real key |
| 2026-11-30 | Both operations and the connection test through the adapter and OBLIX's HTTP client, made-up key | authentication failed: the API key, as expected |
