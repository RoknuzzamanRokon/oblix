# MG Holiday (MG Bedbank)

Everything OBLIX relies on about MG Holiday's Jarvis API, and where each fact came from.
The code in the folder above follows this file. When a fact changes, update this file and
the code in the same change.

**Status:** built on 2026-11-30 from integrations that already work against MG, and
listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the agency code, user name or password here: they belong in the dashboard
(connection > Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/mgholiday_rate.py` (`search_hotels`) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_mgholiday_raw`), `raw_content_create/supplier/mgholiday/full_details_save_follow_a_hotel_code.py` |
| Login retry, error codes, limits | `cache-rate-supplier/rateUpdate/mgholiday_rate.py`, `RUN_RATES.md` |
| Error format | live calls with made-up credentials, 2026-11-30 |

MG documentation links: _to add_.

## Environment

| Base URL | Allowed host |
|---|---|
| `https://jarvisxml.mgbedbank.com` | `jarvisxml.mgbedbank.com` |

The paths carry the version (`/1.0/...`). formatting_api reads `MGHOLIDAY_BASE_URL` with
`/1.0` in it; in OBLIX the base URL is the host only. No separate test host is known.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `agency_code`, `username`, `password` (sources:
  `MGHOLIDAY_AGENCYCODE`, `MGHOLIDAY_USERNAME`, `MGHOLIDAY_PASSWORD`).
- They go inside every request body:
  `"Login": {"AgencyCode": .., "Username": .., "Password": ..}`. No token, no login call.
  OBLIX adds `Login` and refuses it from the client.
- **MG now and then refuses a login that works** (`JRVXML003`): cache-rate-supplier runs
  stopped on it after 663 and 51 good searches (2026-11-10). OBLIX asks once more, 2
  seconds later, before it reports an authentication failure.

## Request format

Every call is a JSON POST with `Accept: application/json`. **Without that header MG
answers XML**, so OBLIX always sends it. The client sends MG's own body without `Login`,
and gets MG's JSON back as it is.

| OBLIX operation | MG call | Path | Defaults |
|---|---|---|---|
| `availability` | SearchHotel | `POST /1.0/Hotel/SearchHotel` | `Language` En, `DetailLevel` Basic |
| `content` | GetHotelDetail | `POST /1.0/Hotel/GetHotelDetail` | `Language` En, `DetailLevel` full |
| connection test | GetHotelDetail for `CA10000533` | `POST /1.0/Hotel/GetHotelDetail` | as content |

Defaults apply only when the client does not send that field.

### availability

```json
{
  "Rooms": { "Room": [{ "RoomNo": 1, "NoOfAdults": "1", "NoOfChild": "0" }] },
  "Nationality": "BD",
  "Country": "SG",
  "City": "SG-SIN",
  "CheckIn": "2027-01-15",
  "CheckOut": "2027-01-16",
  "Hotels": { "Code": ["SG10000001", "SG10000002"] },
  "Currency": "SGD",
  "AvailFlag": true
}
```

- **One city per search**: `Country` plus `City` (MG's city code, e.g. `SG-SIN`) and
  hotel codes of that city. Hotels of another city are not answered (`JRVXML090`); a
  search without a city is refused. cache-rate-supplier takes the city code from
  `r_mgholiday_destination` (country code + city name).
- Up to about 2000 hotel codes (2500 gave `JRVXML007`). Answers are big: 100 hotels about
  10 MB in about 10 s. A search takes 2 to 3 s even for one hotel.
- `DetailLevel`: `Basic` is the smallest answer, `Full` is bigger, other values give
  `JRVXML157`.
- `Currency`: cache-rate-supplier searches in SGD; the account may not search in USD
  (`JRVXML060` "You are not allowed to book in this currency").
- Answer: `{"status": true, "currency": "SGD", "hotels": {"hotel": [{"code",
  "roomDetails": [{"name", "mealPlan", "netPrice", "availFlag", ...}]}]}}`. `mealPlan`
  `RO` is room only, `BDBF` breakfast.

### content

```json
{ "HotelCode": "CA10000533" }
```

- Answer: `{"status": true, "hotel": {"hotelCode": .., ...}}`. formatting_api keeps
  `hotel` and treats an answer without it as no data.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_mgholiday_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/mgholiday/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"Rooms": {"Room": [{"RoomNo": 1, "NoOfAdults": "1", "NoOfChild": "0"}]},
       "Nationality": "BD", "Country": "SG", "City": "SG-SIN",
       "CheckIn": "2027-01-15", "CheckOut": "2027-01-16",
       "Hotels": {"Code": ["SG10000001", "SG10000002"]},
       "Currency": "SGD", "AvailFlag": true}'
```

- One city per search: `Country`, `City` and hotel codes of that city.
- 100 hotels answer about 10 MB; OBLIX accepts answers up to 30 MB.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/mgholiday/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"HotelCode": "CA10000533"}'
```

## Errors

MG answers HTTP 200 also for errors: `{"status": false, "errorCode": "JRVXML...",
"errorMessage": ".."}`.

| Code | Meaning | OBLIX |
|---|---|---|
| JRVXML003 | "Authenticated Failed. Please check your API credentials" | asked once more; twice = authentication failed |
| JRVXML210 | "Credit Balance is not available. Please contact MG Sales PIC." | supplier error: MG has to fix the account |
| JRVXML060 | "No data matching with requested criteria" (no rates; also a currency the account may not use) | returned to the client as it is |
| JRVXML090 | "Insufficient Data for (Hotel)": none of the hotels is in that city | returned to the client as it is |
| JRVXML007 | "Invalid request format" (also too many hotels) | returned to the client as it is |
| JRVXML157 | unknown `DetailLevel` | returned to the client as it is |
| HTTP 429 | | supplier error, rate limit |
| other HTTP status | | supplier error with that status |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotel codes per search | about 2000 (2500 gave JRVXML007); 100 used | mgholiday_rate.py |
| Cities per search | 1 | mgholiday_rate.py |
| Searches at the same time | 2 used; 8 gave 1.9 searches a second | mgholiday_rate.py, RUN_RATES.md |

## Open questions

- MG documentation links and a test host.
- How often a working login is refused, and how long it lasts.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | GetHotelDetail and SearchHotel with made-up credentials, with and without `Accept: application/json` | HTTP 200, `{"status": false, "errorCode": "JRVXML003", ...}` as JSON; without the header the same error as XML (`<HotelDetail><ErrorCD>`). An empty body gives `JRVXML007` |
| 2026-11-30 | Both operations and the connection test through the adapter, made-up credentials | asked twice, then authentication failed, as expected |
