# eBookingCenter

Everything OBLIX relies on about eBookingCenter's reseller API, and where each fact came
from. The code in the folder above follows this file. When a fact changes, update this
file and the code in the same change.

**Status:** availability built on 2026-11-29 from an integration that already works, and
listed in `BUILTIN_MODULES`. **Content is not built:** no existing integration fetches
it and the API documentation is not public. Not yet tried through OBLIX with real
credentials.

Never save the user name or password here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability and tokens | `cache-rate-supplier/rateUpdate/ebookinghotel_rate.py` (`get_token`, `fetch_hotels`) |
| Content | none found: not in formatting_api; `raw_content_create/supplier/iryx/irix.py` only downloads a mapping archive (zip) |
| Content fields used downstream | `masterData-intoDB/formating.py` (`_format_ebookinghotel_data`): `HotelDetails.ID`, `Name`, `Address`, `CountryID`, `CityID`, `Gallery.GalleryImage`, `Facilities.Facility`, `Descriptions` |
| Token error format | live call with wrong credentials, 2026-11-29 |
| Documentation | not public; every path under `/tbs/reseller/api/` needs a token, including any API description |

## Environment

| Base URL | Allowed host |
|---|---|
| `https://www.ebookingcenter.com` (host only: the adapter adds `/tbs/reseller/...`) | `www.ebookingcenter.com` |

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `username`, `password` (cache-rate-supplier:
  `EBOOKING_USERNAME`, `EBOOKING_PASSWORD`).
- OAuth2 client credentials: `POST /tbs/reseller/oauth2/token` with
  `Authorization: Basic base64(username:password)` and the form
  `grant_type=client_credentials&scope=read:hotels-search`. Answer: `access_token`,
  `expires_in`.
- Calls send `Authorization: Bearer <token>`.
- Tokens are cached in memory per connection, credentials and scope, renewed five
  minutes before they expire, and never logged or returned to clients. On a 401 OBLIX
  gets a new token and tries once more.
- OBLIX's built-in `oauth2_client_credentials` is not used: it sends the client ID and
  secret in the form body, and eBookingCenter is only known to accept Basic.

## Operation mapping

| OBLIX operation | eBookingCenter endpoint | Method and path | Code |
|---|---|---|---|
| `availability` | Hotel search, synchronous | `POST /tbs/reseller/api/hotels/v1/search/sync` | `../operations/availability.py` |
| `content` | not built | | |
| connection test | token request (scope `read:hotels-search`) | `POST /tbs/reseller/oauth2/token` | `../adapter.py` |

### availability

```json
{
  "checkIn": "2027-01-15",
  "checkOut": "2027-01-17",
  "occupancy": { "rooms": [{ "adults": "2", "childrenAges": [] }], "leaderNationality": 533 },
  "sellingChannel": "B2B",
  "accommodation": [12345, 67890],
  "language": "en_GB"
}
```

- Up to 200 `accommodation` ids; more gives HTTP 400. 200 ids take about 20 seconds,
  so raise the connection timeout to 60 seconds.
- `leaderNationality` is eBookingCenter's own country id (533 in cache-rate-supplier).
- Answer: `hotels[]` with `index`, `minPrice` (`value`, `currency`), `boardBasis[]`
  (`code` RO / BB, `price`), `offers[]` (`rooms[]`, `packages[]`).

## Calling OBLIX

A client token with the Availability scope, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_ebookinghotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/ebookinghotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"checkIn": "2027-01-15", "checkOut": "2027-01-17",
       "occupancy": {"rooms": [{"adults": "2", "childrenAges": []}],
                     "leaderNationality": 533},
       "sellingChannel": "B2B", "accommodation": [12345, 67890],
       "language": "en_GB"}'
```

- Up to 200 `accommodation` ids; 200 take about 20 s, so set the connection timeout to 60 s.
- Content is not built for this supplier.

## Errors

| eBookingCenter answer | OBLIX reports |
|---|---|
| token 401 `invalid_client` / 400 | "eBookingCenter rejected the user name or password." |
| search 401 twice (new token refused too) | authentication failed |
| search 403 | the account may not use this API (scope) |
| 429 | supplier error, rate limit |
| other 4xx / 5xx | supplier error with the status code |

## Limits

| Limit | Value | Source |
|---|---|---|
| Ids per search | 200 | ebookinghotel_rate.py |
| Parallel searches | 4 work; 24 gave read timeouts | ebookinghotel_rate.py |

## Open questions

- **Content:** which endpoint gives `HotelDetails` (the shape masterData-intoDB reads)
  and which scope it needs. Needs eBookingCenter's reseller API documentation.
- Whether the token endpoint also accepts the client ID and secret in the form body
  (then the built-in OAuth2 strategy would do).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-29 | Token endpoint with wrong credentials | 401 `{"error": "invalid_client"}`, as the code expects |
