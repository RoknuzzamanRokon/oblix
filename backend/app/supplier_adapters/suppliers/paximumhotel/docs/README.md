# Paximum (SAN TSG TourVisio API)

Everything OBLIX relies on about Paximum's API, and where each fact came from. The code
in the folder above follows this file. When a fact changes, update this file and the
code in the same change.

**Status:** built on 2026-11-30 from two integrations that already work against Paximum,
and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the credentials here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/paximumhotel_rate.py` (`login`, `fetch_hotels`), `RUN_RATES.md` |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`authentication_paximum`, `fetch_paximum_raw`); `raw_content_create/supplier/paximum/row_data_collection.py` (same call, stage host) |
| Login, token | SAN TSG TourVisio documentation: https://docs.santsg.com/tourvisio/authentication/ |
| PriceSearch, GetProductInfo | SAN TSG TourVisio documentation, hotel product: https://docs.santsg.com/tourvisio/hproduct/ |
| Error format, routes | live calls with made-up credentials, 2026-11-30 |

The documentation gives sample requests and answers, not types, limits or error codes;
those come from the sources and the live calls.

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Live (connection base URL) | `https://service.paximum.com` | `service.paximum.com` |
| Stage (raw_content_create's older script) | `http://service.stage.paximum.com` | not usable: OBLIX asks for https |

Every path starts with `/v2/api/`, so the base URL is the host only.

The static content download in formatting_api (`download_paximumhotel_static_zip.py`,
`http://media.paximum.com/static-data/paximum-static-data.zip`) is a file, not an API
call: OBLIX does not offer it.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `agency`, `user`, `password` (source: `PAXIMUM_AGENCY`,
  `PAXIMUM_USER`, `PAXIMUM_PASSWORD`).
- `POST /v2/api/authenticationservice/login` with `{"Agency", "User", "Password"}`
  answers `body.token` (and `expiresOn`, `tokenId`, `userInfo`). Every other call sends
  `Authorization: Bearer <token>`.
- A token is valid 2 hours. OBLIX keeps it in memory 90 minutes per connection and
  credentials, as cache-rate-supplier does, and logs in again sooner when a call
  answers `TokenRequired` or HTTP 401 (one retry). `expiresOn` is not used.
- Wrong credentials: HTTP 200, `success` false, `InvalidUserInfo` "Incorrect username or
  password. Please check.". cache-rate-supplier tries a refused login 3 times before it
  stops; OBLIX reports it at once.
- The connection test logs in afresh; it runs no search.

## Request format

The client sends Paximum's own JSON body; OBLIX logs in, adds the token and the
defaults below when they are not sent. The client's values win.

| OBLIX operation | Paximum | Path | OBLIX adds |
|---|---|---|---|
| `availability` | PriceSearch | `/v2/api/productservice/pricesearch` | `productType` 2, `checkAllotment` true, `checkStopSale` true, `getOnlyDiscountedPrice` false, `getOnlyBestOffers` false, `culture` "en-US" |
| `content` | GetProductInfo | `/v2/api/productservice/getproductinfo` | `productType` 2, `ownerProvider` 2, `culture` "en-US" |

Paths are not case sensitive (`getproductInfo` in the sources reaches the same method);
an unknown path answers `HttpRequestRouteNotFound`.

### availability

```json
{
  "Products": ["100021", "339163"],
  "roomCriteria": [{ "adult": 2 }],
  "nationality": "BD",
  "checkIn": "2027-01-15",
  "night": 1,
  "currency": "USD"
}
```

- Hotels by id (`Products`), or by location: `"arrivalLocations": [{"id": "23494",
  "type": 2}]` (documentation). Children: `"roomCriteria": [{"adult": 2, "childAges":
  [5]}]`.
- `getOnlyBestOffers` false: with true Paximum gives only the cheapest offer of each
  hotel (RO or BB, never both). With false the answer is about 11 times bigger and
  about as fast (cache-rate-supplier's note). A client that needs only the cheapest
  offer can send true.
- 1000 hotels per search: about 5 s and 3.7 MB, no hotel lost against 10 x 100. 2000:
  8 s and 12.7 MB, **more than OBLIX accepts** (10 MB, `supplier_max_response_bytes`).
- Answer: `{"header": {"success", "messages"}, "body": {"hotels": [{"id", "provider",
  "offers": [{"isAvailable", "price": {"amount", "currency"}, "rooms": [{"roomName",
  "boardName", "boardGroups"}]}]}]}}`.
- Boards: cache-rate-supplier uses the board group names "Room Only" / "Bed and
  Breakfast"; group ids change between answers, names do not.
- An optional `/v2/api/productservice/hotelpricesearch` ("to improve performance",
  documentation) is not used: the sources use `pricesearch`.

### content

```json
{ "product": "100021" }
```

- One hotel per call. `ownerProvider` is the hotel's `provider` in a PriceSearch answer;
  the documentation says it is needed only when the agency has several providers.
- Answer: `{"header": {...}, "body": {"hotel": {"id", "name", "stars", "address",
  "rooms", "mediaFiles", ...}}}`.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_paximumhotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/paximumhotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"Products": ["100021", "339163"], "roomCriteria": [{"adult": 2}],
       "nationality": "BD", "checkIn": "2027-01-15", "night": 1, "currency": "USD"}'
```

- Up to 1000 hotels per search (about 3.7 MB); 2000 answer more than OBLIX accepts.
- For only the cheapest offer of each hotel send `"getOnlyBestOffers": true`.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/paximumhotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"product": "100021"}'
```

## Errors

Paximum answers HTTP 200 for its own errors: `{"header": {"success": false, "messages":
[{"id", "code", "messageType", "message"}]}}`.

| Paximum answer | OBLIX |
|---|---|
| Login: `InvalidUserInfo`, or HTTP 401 / 403 | authentication failed: agency, user or password |
| Login: another message (e.g. `ParameterCanNotBeNull`) or no token | supplier error "Paximum login failed: <code>: <message>" |
| `TokenRequired` ("Token Required !": missing, expired or unknown token) or HTTP 401 | a new token and one retry; refused again: authentication failed |
| `PriceNotFound` (no hotel has a price), `NotSupportedPriceSearchCurrency` (comes and goes for the same search; cache-rate-supplier retries it), `RoomDetailNotFound` (content), any other message | returned to the client as it is |
| HTTP 429 / other | rate limit / supplier error with the status |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotels per search | 1000 used (see above) | paximumhotel_rate.py |
| Searches at the same time | 4 used; 8 about 120 a minute, 16 about 210, no errors | paximumhotel_rate.py, RUN_RATES.md |
| Token | valid 2 hours, kept 90 minutes | paximumhotel_rate.py |
| Answer size | OBLIX refuses answers over 10 MB | OBLIX settings |

## Open questions

- Whether `hotelpricesearch` answers the same body faster.
- Whether a refused login can be temporary (cache-rate-supplier retries it; why is not
  recorded).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | Login, PriceSearch and GetProductInfo on service.paximum.com, made-up credentials / no token / a made-up token | login: HTTP 200 `InvalidUserInfo`; both calls: HTTP 200 `TokenRequired`; an unknown path: `HttpRequestRouteNotFound`; `getproductInfo` and `getproductinfo` both exist |
| 2026-11-30 | Both operations and the connection test through the adapter and OBLIX's HTTP client, made-up credentials | authentication failed: agency, user or password, as expected |
