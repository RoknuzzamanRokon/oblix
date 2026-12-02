# Agoda

Everything OBLIX relies on about Agoda, and where each fact came from. The code in the
folder above follows this file. When a fact changes, update this file and the code in the
same change.

**Status:** built on 2026-11-29 from two integrations that already work against Agoda,
and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the site ID or API key here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/agoda_rate.py` (`fetch_properties`) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_agoda_raw`) |
| Error ids, HTTPS on the feed host | live calls without valid credentials, 2026-11-29 |

Agoda documentation links: _to add_.

## Environments

Agoda affiliate has no separate test system: sandbox and production connections use the
same hosts, with whatever site ID and API key they are given.

| Used for | Base URL | Allowed host |
|---|---|---|
| Availability (connection base URL) | `https://affiliateapi7643.agoda.com` | `affiliateapi7643.agoda.com` |
| Content feed (built into the adapter) | `https://affiliatefeed.agoda.com` | `affiliatefeed.agoda.com` |

Both hosts must be in the supplier's allowed hosts. formatting_api calls the feed over
plain `http`; OBLIX uses `https`, which the feed host serves too.

## Authentication

- OBLIX auth type: `custom` (the adapter adds the credentials itself, `../auth.py`).
- Credentials per connection: `site_id`, `api_key`.
- Availability: header `Authorization: <site_id>:<api_key>`.
- Content feed: query parameters `site_id=<site_id>&apikey=<api_key>`. That is how the
  feed works; OBLIX never logs query strings.

## Operation mapping

| OBLIX operation | Agoda API | Method and URL | Client sends | Code |
|---|---|---|---|---|
| `availability` | Affiliate Lite API v4, property availability | `POST {base}/api/v4/property/availability` | the Agoda JSON body | `../operations/availability.py` |
| `content` | Data feed 19 (full hotel information) | `GET https://affiliatefeed.agoda.com/datafeeds/feed/getfeed` | `{"mhotel_id": 12345}` | `../operations/content.py` |
| connection test | Lite API (one night at one property), then feed 19 for that property | as above | nothing | `../adapter.py` |

The connection test checks both hosts because Agoda checks the credentials separately for
each. A 404 from the availability call means the base URL is wrong.

### availability

```json
{
  "waitTime": 20,
  "criteria": {
    "propertyIds": [12345, 67890],
    "checkIn": "2027-01-15",
    "checkOut": "2027-01-17",
    "rooms": 1,
    "adults": 2,
    "children": 0,
    "language": "en-us",
    "currency": "USD"
  },
  "features": { "extra": ["rateDetail", "content"] }
}
```

- Up to 100 `propertyIds`. With more than 30, Agoda returns only the cheapest room of
  each hotel, so cache-rate-supplier sends 30 at a time.
- `features.extra`: `rateDetail` adds `totalPayment`, `content` adds `roomName`.
- `waitTime` must stay below the connection timeout (default 30 s, up to 300 s).
  cache-rate-supplier uses `waitTime` 100 with a 120 s timeout.
- Answer: `{"properties": [...]}`, each with `propertyId` and `rooms`.

### content

```json
{ "mhotel_id": 12345 }
```

- `feed_id` defaults to 19 and `mhotel_id` is then required. Other feed parameters pass
  through as query parameters. `site_id` and `apikey` come from the credentials; a
  payload that contains them is rejected.
- Agoda answers XML. OBLIX returns it as JSON in the shape `xmltodict.parse` gives, the
  same as formatting_api: `{"Hotel_feed_full": {"addresses": ..., "hotel_descriptions":
  ..., "facilities": ..., "pictures": ..., "roomtypes": ...}}`.
- A hotel without content comes back with those sections empty (`null`); OBLIX returns
  it as it is. formatting_api treats that as "no data found".

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_agoda_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/agoda/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"waitTime": 20,
       "criteria": {"propertyIds": [12345, 67890], "checkIn": "2027-01-15",
                    "checkOut": "2027-01-17", "rooms": 1, "adults": 2, "children": 0,
                    "language": "en-us", "currency": "USD"},
       "features": {"extra": ["rateDetail", "content"]}}'
```

- Up to 100 `propertyIds`; with more than 30 Agoda answers only the cheapest room of each hotel.
- Keep `waitTime` below the connection timeout.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/agoda/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"mhotel_id": 12345}'
```

- Agoda answers XML; OBLIX returns it as JSON.

## Errors

| Where | Agoda answer | OBLIX reports |
|---|---|---|
| Lite API | 401 `errorMessage.id` 101 | "Agoda does not recognise the site ID." |
| Lite API | 401 id 102 | "Agoda does not recognise the API key." |
| Lite API | 401 id 108 | site ID and API key do not match, or one is missing |
| Lite API | 429 | supplier error, rate limit |
| Lite API | other 4xx / 5xx | supplier error with the status code |
| Feed | 401 with `<error><message>API Key is invalid</message></error>` | authentication failed |
| Feed | an `<error>` element on any other status | supplier error with the feed's code |

For authentication failures OBLIX returns its own explanation, not Agoda's text. Other
errors carry Agoda's code (`details.supplier_code`, `errorMessage.id` or the feed's code)
and at most 300 characters of its message (`details.supplier_message`, credentials
masked), so a client can tell, for example, "no rooms" from a broken request.

## Limits

| Limit | Value | Source |
|---|---|---|
| Availability request rate | cache-rate-supplier keeps to 20 requests a second, 4 at a time | agoda_rate.py |
| Property ids per availability call | 100 (30 to get every room) | agoda_rate.py |
| Response size | OBLIX rejects supplier responses over 30 MB | OBLIX |

## Open questions

- Official Agoda documentation links and the real rate limit.
- Does `waitTime` count seconds? cache-rate-supplier's timeout suggests so.
- Which other data feeds (other `feed_id` values) clients need.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-29 | Both hosts over HTTPS without credentials | Lite API 401 id 108; feed 401 XML "API Key is invalid". Matches the code. |
