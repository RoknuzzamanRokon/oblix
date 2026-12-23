# HyperGuest (direct)

Everything OBLIX relies on about HyperGuest's search and static-data APIs, and where each
fact came from. The code in the folder above follows this file. When a fact changes,
update this file and the code in the same change.

**Status:** built on 2026-12-23 from the user's two example calls and formatting_api's
content call, listed in `BUILTIN_MODULES`. Tried live with the account's token from the
user's PC, both directly (probe scripts) and through the adapter with OBLIX's own HTTP
client (see the Verification log). Search only: OBLIX has no booking call for HyperGuest.

Never save the token here: it belongs in the dashboard (connection > Credentials).

**The name:** `hyperguestdirect` in OBLIX (slug), formatting_api (`hyperguestdirect`) and
the database (`s_hyperguestdirect_master`). "direct" because this is HyperGuest's own API,
not HyperGuest reached through an aggregator.

## Sources

| What | Where |
|---|---|
| Search call (POST, query parameters, Bearer token) | the user's example curl, 2026-12-23 |
| Static call (`/{id}/property-static.json`, Bearer token) | the user's example curl; `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_hyperguestdirect_raw`) |
| Hotel ids | itt_rokon_mapping2: `s_hyperguestdirect_master` (`hotel_id`, 72,431 rows on 2026-12-23); `raw_content_create/supplier/hyperguestdirect/hyperguestdirect_hotel_id_list.txt` |
| `guests` syntax, limits, errors, times, sizes | live probes, 2026-12-23 (Verification log) |

HyperGuest's API documentation was not found on the web, and none was given: every
parameter rule below was found by trying it.

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Connection base URL (availability) | `https://search-api.hyperguest.io` | `search-api.hyperguest.io` |
| Content (the adapter's own host for it) | `https://hg-static.hyperguest.com` | `hg-static.hyperguest.com` |

Both hosts must be in the supplier's allowed hosts. No IP whitelist: the user's PC, which
HyperGuest was never told about, got answers. No sandbox host is known.

## Authentication

- `Authorization: Bearer <token>` on both hosts, the same token. One credential:
  `token` ("HyperGuest token"). The `.env` name in formatting_api is `HYPERGUEST_TOKEN`;
  OBLIX reads no `.env` value for it.
- A wrong or missing token: search HTTP 401 `SN.401` "Invalid authorization"; static
  HTTP **500** `MP.401` "Invalid authorization". Both become `SUPPLIER_AUTH_FAILED`.

## Request format

The client sends HyperGuest's own parameters; OBLIX adds only the token.

| OBLIX operation | HyperGuest call | Client body |
|---|---|---|
| `availability` | `POST /2.0/?<parameters>`, no body | the query parameters as a JSON object |
| `content` | `GET /{hotelId}/property-static.json` on the static host | `{"hotelId": "72786"}` |

### availability

```json
{
  "checkIn": "2027-05-13",
  "nights": 1,
  "guests": "2",
  "customerNationality": "IQ",
  "hotelIds": "78784,72786"
}
```

- OBLIX puts every key in the query string of a POST without a body, as the user's
  example does. A GET works the same (the connection's method decides); a JSON body is
  not read (HyperGuest answers "Hotel list is missing").
- Required: `checkIn`, `nights`, `guests`, `hotelIds`. OBLIX refuses a body without them
  (`VALIDATION_ERROR`, no call). `customerNationality` is optional: without it the same
  search answered the same.
- `checkIn`: `YYYY-MM-DD`, today or later ("Check in date cannot be sooner then today").
- `hotelIds`: HyperGuest's comma-separated ids, or a list (`[78784, 72786]`) that OBLIX
  joins with commas. Digits only. **At most 250**: OBLIX refuses more before calling
  (HyperGuest answers 251 or more with HTTP 500 `SN.500` "Number of properties per
  request cannot exceed 250", and about 500 ids make the URL too long for it: HTTP 400
  "Bad Request" from its uWebSockets server).
- `guests`: rooms separated by `.`; each room is the adults, then `-` and the children's
  ages separated by `,`.

  | `guests` | Read by HyperGuest as (`searchedPax`) |
  |---|---|
  | `2` | one room, 2 adults |
  | `2.1` | two rooms: 2 adults, 1 adult |
  | `1-5` | 1 adult, a child of 5 |
  | `2-5,8` | 2 adults, children of 5 and 8 |
  | `2-5.1` | two rooms: 2 adults and a child of 5; 1 adult |
  | `2,5` | 2 adults, no child (`,` without `-` is ignored) |
  | `2-5-8` | 2 adults, a child of 5 (the second `-` is ignored) |
  | `x` | HTTP 400 `SN.400` "Invalid pax syntax" |

  A child of 0 (`2-0`) found no rooms at Amwaj Rotana (`maxInfantsNumber` 0).
- Any other key goes to HyperGuest as it is (strings and numbers only). `currency=USD`
  changed nothing: each hotel answers in its own currency.

The answer is HyperGuest's JSON as it is:

```
{"results": [{"propertyId", "propertyInfo": {"name", "starRating", "cityName", ...},
              "remarks": [...],
              "rooms": [{"roomName", "roomId", "roomTypeCode", "numberOfAvailableRooms",
                         "searchedPax": {"adults", "children"}, "settings",
                         "ratePlans": [{"ratePlanCode", "ratePlanName", "board",
                                        "payment": {"charge", "chargeType", "chargeAmount"},
                                        "prices": {"net", "sell", "commission", "bar", "fees"},
                                        "cancellationPolicies", "nightlyBreakdown",
                                        "isImmediate", ...}]}]}],
 "timeStamp"}
```

- One entry in `rooms` per room type and asked room: with two rooms (`2-5.1`) every room
  type comes twice, once for each `searchedPax`.
- `board`: `RO`, `BB`, `HB`, `AI` seen.
- `prices.net.price` is for the whole stay of that room (`nightlyBreakdown` has each
  night), in `prices.net.currency`. All 195 rate plans of Amwaj Rotana had
  `payment.chargeType` `net`, and `chargeAmount.price` equal to `prices.net.price`.
- A hotel with nothing for the stay has `"rooms": []`; an id HyperGuest does not have is
  left out (`{"results": []}` for 999999999). 19 of 20 ids from the id list came back.
- Currencies differ per hotel: 100 hotels answered in EUR, PLN, GBP, AED, ISK and USD.

### content

```json
{"hotelId": "72786"}
```

- Exactly one key, `hotelId`, digits only (a number works too): it fills the path, so
  nothing else may reach the URL. Anything else is a `VALIDATION_ERROR`.
- A connection whose content path has no `{hotelId}` gets `ENDPOINT_CONFIGURATION_ERROR`.
- The answer is HyperGuest's JSON as it is: `{"id", "hotelOrganizationId", "hotelChainId",
  "name", "rating", "group", "status", "coordinates", "location", ...}` (475 KB for
  Millennium Plaza Downtown Hotel).

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel ids are examples (Dubai): take real ones from
`s_hyperguestdirect_master` (`hotel_id`).

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/hyperguestdirect/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"checkIn": "2027-05-13", "nights": 1, "guests": "2", "customerNationality": "IQ",
       "hotelIds": "78784,72786"}'
```

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/hyperguestdirect/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"hotelId": "72786"}'
```

## Errors

HyperGuest's errors are JSON `{"error", "errorCode", "errorDetails": [{"message",
"validation", "field"}]}`. The static host answers **every** error with HTTP 500, so its
code and text decide, not the status.

| HyperGuest answer | OBLIX |
|---|---|
| HTTP 401 `SN.401` / HTTP 500 `MP.401` "Invalid authorization" | `SUPPLIER_AUTH_FAILED` "HyperGuest rejected the token.", not retryable |
| HTTP 400 `SN.400` "Validation Error" (bad date, pax syntax, no hotels) | `SUPPLIER_API_ERROR` "HyperGuest refused the request: <message> (<field>).", not retryable |
| HTTP 500 `SN.500` "... cannot exceed 250" | `SUPPLIER_API_ERROR`, not retryable (OBLIX refuses more than 250 ids first) |
| HTTP 500 `MP.undefined` "property with Id ... was not found" | `SUPPLIER_API_ERROR` "HyperGuest has no property with this id.", not retryable |
| HTTP 400 "Bad Request" (HTML, URL too long) | `SUPPLIER_API_ERROR`, not retryable |
| Any other HTTP 500, 429, 502-504 | `SUPPLIER_API_ERROR`, retryable |
| HTTP 200 that is not JSON | `SUPPLIER_API_ERROR` "The supplier did not return JSON." |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotels per availability call | 250 | live 2026-12-23 (`SN.500` above) |
| Time | 2 hotels 0.5-2.4 s; 100 hotels 8.2 s; 200 hotels 18.5 s; 250 hotels 17.5 s; content 1.0-1.2 s | live 2026-12-23 |
| Answer size | Amwaj Rotana alone 1.9 MB (195 rate plans, 1 night); 100 hotels 9.5 MB; 250 hotels 14 MB; content 475 KB. OBLIX refuses over 30 MB | live 2026-12-23 |
| Timeout | 60 s for batches of 250 | adapter notes |
| Calls per second | not published, none seen | |

## Open questions

- HyperGuest's rate limit, and how it answers when it is passed.
- The largest answer: a batch of 250 big hotels (like Amwaj Rotana, 1.9 MB alone) could
  pass OBLIX's 30 MB limit (`SUPPLIER_RESPONSE_TOO_LARGE`: send fewer hotels).
- Whether `customerNationality` changes prices (IQ and none answered the same for one
  hotel).
- Whether a parameter chooses the currency (`currency` did not).
- Which `payment.charge` / `chargeType` values other than `agent` / `net` exist, and
  what `isImmediate` false means for a rate plan (all seen were true).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-12-23 | From the user's PC, probe scripts (httpx), account's token: search 78784,72786, 2027-05-13, 1 night, 1 adult, IQ, by POST and by GET | both HTTP 200, 1.9 MB: Amwaj Rotana 195 rate plans (RO, BB, HB, AI; lowest net 467.57 AED), Millennium Plaza `rooms` [] |
| 2026-12-23 | Same: wrong token, no token, past date, no `hotelIds`, unknown hotel, a JSON body instead of the query | 401 `SN.401` twice; 400 `SN.400` "Check in date cannot be sooner then today"; 400 "Hotel list is missing"; `{"results": []}`; 400 "Hotel list is missing" |
| 2026-12-23 | Same: `guests` x, 2, 2,5, 2.2, 2,5.1, 1-5, 2-5,8, 2-5-8, 2-5.1, 2-0; `nights` 2; `currency` USD; no nationality | see the `guests` table; `currency` and nationality changed nothing |
| 2026-12-23 | Same: 20, 100, 200, 250, 300, 400, 500 ids from the id list | 19 / 95 / 193 / 241 hotels back; 300 and 400: 500 `SN.500` "cannot exceed 250"; 500: 400 "Bad Request" |
| 2026-12-23 | Same: static 72786, wrong token, no token, 999999999 | 200, 475 KB; 500 `MP.401` twice; 500 `MP.undefined` "property with Id 999999999 was not found" |
| 2026-12-23 | Through the adapter with OBLIX's `SupplierHttpClient`: connection test, with a wrong token; availability 78784,72786, as a list with `2-5.1`, past date; content 72786, 999999999, wrong token | "HyperGuest accepted the token." (1.3 s); `SUPPLIER_AUTH_FAILED` SN.401; 2 hotels 195 rooms (1.3 s); 390 rooms; `SUPPLIER_API_ERROR` naming `checkIn`, not retryable; content 200; not-found not retryable; `SUPPLIER_AUTH_FAILED` MP.401 |
