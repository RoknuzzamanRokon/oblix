# Stuba-TGX (Stuba through TravelgateX)

Everything OBLIX relies on about reaching Stuba through TravelgateX's Hotel-X GraphQL API,
and where each fact came from. The code in the folder above follows this file. When a
fact changes, update this file and the code in the same change.

**Name:** slug `stuba-tgx`, supplier code `STUBA-TGX`, name "Stuba-TGX". This adapter does
not call Stuba itself: every call goes to TravelgateX, which calls Stuba. The slug `stuba`
is kept for an adapter that calls Stuba's own API directly. Until 2026-12-03 this adapter
had the slug `stuba`; migration 0013 renamed the supplier row.

**Status:** built on 2026-11-30 from two integrations that already work against
TravelgateX, and listed in `BUILTIN_MODULES`. Both operations tried with Stuba's real key
the same day (see the verification log).

Never save the API key here: it belongs in the dashboard (connection > Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/stuba_rate.py` (`fetch_options`, `QUERY`) |
| Content | `raw_content_create/supplier/tgx_gtr/stuba/raw_file_collection.py` (`fetch_hotels`); formatting_api has no Stuba content function |
| Option, room, price and cancel-policy fields | TravelgateX API reference: https://docs.travelgate.com/api/types/objects/hotel-option-search (and `room`, `room-price`, `price`, `cancel-policy`, `cancel-penalty`, `occupancy`, `pax`, `hotel-search`, `warning`), read 2026-11-30; **checked against the search host's own schema** (GraphQL introspection of `HotelOptionSearch` with the real key), which differs: see below |
| Search documentation | https://docs.travelgate.com/docs/apis/for-buyers/hotel-x-pull-buyers-api/booking-flow/search |
| Error format | live calls with a made-up key and with the real key, 2026-11-30 |

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Search (connection base URL) | `https://api-shopping.travelgate.com` + `/graphql` | `api-shopping.travelgate.com` |
| Content (fixed in the adapter) | `https://api.travelgatex.com/` | `api.travelgatex.com` |

Content goes to another host than searches, as in the sources, so **both hosts must be
allowed**. Content's URL is the operation's own default base URL; a connection can still
override it. The connection's base URL is the search host only, without `/graphql`.

The search host does not serve content: a `hotels` query there answers HTTP 422
"GraphQL operation is not available in this schema".

## Authentication and settings

- OBLIX auth type: `custom` (`../auth.py`).
- Credential per connection: `api_key` (source: `TRAVELGETGTR_API_KEY`, spelled so),
  sent as `Authorization: Apikey <key>` with `TGX-Content-Type: graphqlx/json`.
- The key alone does not pick the supplier. Every request names:

  | Setting | Meaning | On each connection | Our account (cache-rate-supplier) |
  |---|---|---|---|
  | `access` (TGX access) | the access code TravelgateX gave the account for Stuba ("Supplier ID" in TGX) | **required**, digits | `32093` |
  | `client` (TGX client) | the account's TravelgateX client (search settings) | **required** | `globaltravel` |
  | `context` (TGX context) | Stuba's supplier code in TravelgateX (search settings) | optional, default `RXML` | `RXML` |

  They are not secret, so they live in the connection's auth config. The access and the
  client belong to a TravelgateX account, not to Stuba: another account has its own. So
  they have no default. The dashboard asks for them when the connection is created
  (`auth_config` on `POST /admin/profiles`). A connection without them is not ready, and
  OBLIX refuses its calls with `CREDENTIAL_CONFIGURATION_ERROR` before reaching
  TravelgateX. Until 2026-12-03 the adapter used `32093` / `globaltravel` when they were
  not set; migration 0014 wrote those into the connections made before.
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

### Hotel codes

| Where | Form | Example |
|---|---|---|
| content (`hotelData.hotelCode`, `criteriaHotels.hotelCodes`) | `<destination>#<Stuba hotel number>` | `1007605#354886612` |
| search (`criteriaSearch.hotels`, `options.hotelCode`) | the Stuba hotel number | `354886612` |

raw_content_create keeps the part after `#`; cache-rate-supplier searches those numbers.
A content query with the number alone answers `count` 0 and one node with `hotelData`
null.

### availability

```json
{
  "criteriaSearch": {
    "checkIn": "2027-01-15",
    "checkOut": "2027-01-16",
    "occupancies": [{ "paxes": [{ "age": 30 }, { "age": 30 }] }],
    "hotels": ["354886612", "354886565"],
    "currency": "SGD",
    "markets": ["ES"],
    "language": "en",
    "nationality": "SG"
  }
}
```

- 100 hotels per search. Bigger searches answer fewer hotels (1000 in one: 375 with
  rates; as 10 x 100: 589). One search takes 10 to 12 s. 30 hotels in Vlore answered
  about 250 KB with this query.
- The query asks, per option: `id`, `supplierCode`, `accessCode`, `markets`, `hotelCode`,
  `hotelCodeSupplier`, `hotelName`, `boardCode`, `boardCodeSupplier`, `paymentType`,
  `status`, `rateRules`, `remarks`, `occupancies`, `rooms` (with `roomPrice`), `price`
  (`currency binding net gross`), `cancelPolicy` (with `cancelPenalties`), plus the
  search's `context`, `errors` and `warnings`. cache-rate-supplier asks fewer fields:
  the full example query answers about 8 times more bytes.
- **The API reference is not the search host's schema.** The reference names `market`
  (a string); the search host has `markets` (a list) and refuses the whole query for the
  one unknown field (HTTP 480 "Cannot query field \"market\" on type
  \"HotelOptionSearch\". Did you mean \"markets\"?"). Check a changed query against the
  host itself (introspection works with the key: `{ __type(name: "HotelOptionSearch") {
  fields { name } } }`). The host also has `supplements`, `surcharges`, `addOns`,
  `amenities`, `rateRulesExtended` and `aggregationGroupKey`, not asked.
- Board codes in cache-rate-supplier: `1000041` room only, `1` bed and breakfast. Only
  options with `status` `OK` are bookable.
- Answer: `{"data": {"hotelX": {"search": {"context", "errors", "warnings", "options"}}}}`.

### content

```json
{ "criteriaHotels": { "hotelCodes": ["1007605#354886612"] } }
```

- Without `hotelCodes` TravelgateX pages through every hotel of the access: send the
  answer's `token` back as `token` for the next page. The last page has no token.
- The query is the one raw_content_create downloads Stuba's content with (hotel data,
  check-in / check-out, location, contact, descriptions, medias, amenities).
- Answer: `{"data": {"hotelX": {"hotels": {"token", "count", "edges": [{"node":
  {"createdAt", "updatedAt", "hotelData"}}]}}}}`.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_stuba_master`. Searches take the Stuba hotel number, content the
`<destination>#<number>` form (see Hotel codes).

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/stuba-tgx/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"criteriaSearch": {"checkIn": "2026-12-20", "checkOut": "2026-12-21",
       "occupancies": [{"paxes": [{"age": 30}, {"age": 30}]}],
       "hotels": ["354886612", "354886565"], "currency": "SGD", "markets": ["ES"],
       "language": "en", "nationality": "SG"}}'
```

- Only the GraphQL variables; OBLIX sends the query.
- 100 hotels per search; one search takes 10 to 12 s.

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/stuba-tgx/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"criteriaHotels": {"hotelCodes": ["1007605#354886612"]}}'
```

- Without `hotelCodes` every hotel of the access comes page by page: send the answer's `token` back as `token`.

## Errors

| TravelgateX answer | OBLIX |
|---|---|
| HTTP 401 `Unauthorized` (search host, text) or `{"errors": [{"message": "Authorization not allowed"}]}` (content host) | authentication failed: the API key |
| `search.errors` with `ACCESS_ERROR` ("No valid accesses found") | authentication failed: the key may not use that access |
| `search.errors` with another code (e.g. `ALL_PROCESSES_FAILED`: Stuba overloaded, or no hotel code known; the `warnings` then say e.g. "Access `32093` returned: No results found") | returned to the client as it is; cache-rate-supplier retries it |
| HTTP 480 `{"errors": [{"message": ...}], "data": null}`: the request does not fit the schema ("variable.criteriaSearch.checkIn must be defined", "variable.criteriaSearch.foo unknown field", an unknown query field) | supplier error "TravelgateX refused the request: <message>" (first 500 characters), status 480 |
| HTTP 422 "GraphQL operation is not available in this schema" (text): the query went to the wrong host | supplier error "TravelgateX refused the request: <text>", status 422 |
| HTTP 200 with top-level GraphQL `errors` (e.g. `"Internal Server Error"` with `search` null for a `checkIn` that is not a date) | returned to the client as it is |
| HTTP 429 / other | rate limit / supplier error with the status |

The connection test fails on any top-level GraphQL error and shows its message.

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotels per search | 100 used (see above) | stuba_rate.py |
| Searches at the same time | 4 used; 8 gave 42 a minute; 16 about 20% fewer hotels; 32 `ALL_PROCESSES_FAILED` | stuba_rate.py, RUN_RATES.md |
| Answer size | OBLIX refuses answers over 30 MB (`supplier_max_response_bytes`) | OBLIX settings |

## Open questions

- Whether `api.travelgatex.com/graphql` serves content the same as `/` (both answered
  401 to a made-up key).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | A search on api-shopping.travelgate.com/graphql and a hotels query on api.travelgatex.com, made-up key | 401: `Unauthorized` (text) on the search host, `{"data": null, "errors": [{"message": "Authorization not allowed"}]}` on the content host. The key is checked before the query, so a query cannot be validated without a real key |
| 2026-11-30 | Both operations and the connection test through the adapter and OBLIX's HTTP client, made-up key | authentication failed: the API key, as expected |
| 2026-11-30 | Real key, through OBLIX (`/api/v1/connections/stuba/...`) | content: HTTP 200. availability: **HTTP 480**, which OBLIX showed only as "The supplier returned an error." |
| 2026-11-30 | The 480's body, with the real key | `Cannot query field "market" on type "HotelOptionSearch". Did you mean "markets"?`. Introspection of `HotelOptionSearch` confirmed `markets`; query fixed, 480 and 422 now carry TravelgateX's message |
| 2026-11-30 | Fixed search query, real key, 30 hotels in Vlore (`354886565` ... `439836385`), 2026-12-20 to 21 | HTTP 200, about 250 KB, options with every asked field (e.g. Mare Blu Hotel Bar `354886612`, board `1`, SGD 51.81, refundable, deadline 2026-12-11) |
| 2026-11-30 | Same query, hotels `12345`, `67890` | `ALL_PROCESSES_FAILED`, warning "Access `32093` returned: No results found" |
| 2026-11-30 | Search with `criteriaSearch.foo`; without `checkIn`; `checkIn` 5 | 480 "unknown field"; 480 "must be defined"; 200 with `errors` "Internal Server Error" |
| 2026-11-30 | Content query, real key, `1007605#354886612` and `354886612`; a `hotels` query on the search host | about 10 KB of hotel data; `count` 0 with `hotelData` null; 422 "GraphQL operation is not available in this schema" |
