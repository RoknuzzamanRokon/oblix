# TBO Holidays

Everything OBLIX relies on about TBO's Hotel API, and where each fact came from. The
code in the folder above follows this file. When a fact changes, update this file and
the code in the same change.

**Status:** built on 2026-11-30 from two integrations that already work against TBO, and
listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the user name or password here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/tbohotel_rate.py` (`fetch_hotels`) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_tbohotel_raw`) |
| IP whitelist, error 402 | `tbohotel_rate.py`, `cache-rate-supplier/rateUpdate/RUN_RATES.md` |
| Error format | live calls with made-up credentials, 2026-11-30 |

TBO documentation links: _to add_.

## Environment

| Base URL | Allowed host |
|---|---|
| `https://apiwr.tboholidays.com` | `apiwr.tboholidays.com` |

Older scripts (HITA-with-FASTapi, raw_content_create) use
`https://api.tbotechnology.in/TBOHolidays_HotelAPI`; the current sources use
`apiwr.tboholidays.com`. No separate test host is known.

**IP whitelist:** TBO answers only IP addresses it has whitelisted. From any other
address every call gets Status 401 "Request blocked: IP not whitelisted"
(cache-rate-supplier works on the server, not on a PC). The server that runs OBLIX has
to be whitelisted by TBO.

## Authentication

- OBLIX auth type: `basic` (built in; no TBO code touches the credentials).
- Credentials per connection: `username`, `password` (source: `TOB_USERNAME`,
  `TOB_PASSWORD`, spelled TOB).
- formatting_api sends a ready-made `TBO_AUTHENTICATION` header instead (`Basic` and
  base64 of `user:password`). If that is another account than `TOB_*`, one OBLIX
  connection holds one account, so that account has to be allowed to use both calls.
  The connection test only tries the content call.

## Request format

Every call is a JSON POST with `Accept: application/json`. The client sends TBO's own
body and gets TBO's JSON back as it is.

| OBLIX operation | TBO call | Path | Defaults |
|---|---|---|---|
| `availability` | Search | `POST /HotelAPI/Search` | `ResponseTime` 23, `IsDetailedResponse` false |
| `content` | Hoteldetails | `POST /HotelAPI/Hoteldetails` | `Language` en |
| connection test | Hoteldetails for `1000000` | `POST /HotelAPI/Hoteldetails` | as content |

Defaults apply only when the client does not send that field.

### availability

```json
{
  "CheckIn": "2027-01-15",
  "CheckOut": "2027-01-16",
  "HotelCodes": "1000000,1000001",
  "GuestNationality": "BD",
  "PreferredCurrencyCode": "USD",
  "PaxRooms": [{ "Adults": "2" }],
  "Filters": { "Refundable": "all", "NoOfRooms": 0, "MealType": "All" }
}
```

- `HotelCodes` is one string, codes joined with `,`. TBO recommends 100 codes per search.
- `Filters.NoOfRooms` 0 asks every room of a hotel. With 1, TBO answers one room per
  hotel, so a hotel gets a room-only or a breakfast rate, never both.
- `ResponseTime`: seconds TBO waits for its own suppliers.
- `PreferredCurrencyCode` USD may still answer in the account's currency (e.g. SGD).
- Answer: `{"Status": {"Code": 200, ...}, "HotelResult": [{"HotelCode", "Currency",
  "Rooms": [{"Name": [...], "MealType", "TotalFare", ...}]}]}`. `MealType` `Room_Only`
  or `BreakFast`.

### content

```json
{ "Hotelcodes": "1000000" }
```

- Note the spelling `Hotelcodes` (lower-case c), as formatting_api sends it.
- Answer: `{"Status": {"Code": 200, ...}, "HotelDetails": [{...}]}`, the same dict
  formatting_api's `fetch_tbohotel_raw` returns.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_tbohotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/tbohotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"CheckIn": "2027-01-15", "CheckOut": "2027-01-16",
       "HotelCodes": "1000000,1000001", "GuestNationality": "BD",
       "PreferredCurrencyCode": "USD", "PaxRooms": [{"Adults": "2"}],
       "Filters": {"Refundable": "all", "NoOfRooms": 0, "MealType": "All"}}'
```

- `HotelCodes` is one string, codes joined with `,`; TBO recommends 100 per search.
- TBO answers only whitelisted IP addresses.

Content:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/tbohotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"Hotelcodes": "1000000"}'
```

- Note the spelling `Hotelcodes`.

## Errors

TBO answers HTTP 200 also for errors, with `{"Status": {"Code": .., "Description": ..}}`.

| Status.Code | Description | OBLIX |
|---|---|---|
| 200 | Successful | the answer |
| 201 | "No Available rooms for given criteria" | returned to the client as it is |
| 401 | "Access Credentials is incorrect" | authentication failed: user name or password |
| 401 | "Request blocked: IP not whitelisted" | authentication failed: IP not whitelisted |
| 402 | "Due to outstanding invoices, agency is blocked." (since 2026-11-16) | supplier error: TBO has to unblock the account |
| other | | returned to the client as it is |
| HTTP 401 / 429 / other | | authentication failed / rate limit / supplier error |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotel codes per search | 100 recommended | TBO documentation, quoted in tbohotel_rate.py |
| Searches at the same time | 4 used | tbohotel_rate.py |

## Open questions

- TBO documentation links and a test host.
- Whether `TBO_AUTHENTICATION` (formatting_api) and `TOB_*` (cache-rate-supplier) are
  the same account.
- The account was blocked for unpaid invoices on 2026-11-16 (error 402); check it is
  unblocked before testing.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | Hoteldetails, Search and CountryList with made-up credentials and with none | HTTP 200, `{"Status": {"Code": 401, "Description": "Access Credentials is incorrect"}}` on all: credentials are checked before the IP |
| 2026-11-30 | Both operations and the connection test through the adapter and OBLIX's HTTP client, made-up credentials | authentication failed: user name or password, as expected |
