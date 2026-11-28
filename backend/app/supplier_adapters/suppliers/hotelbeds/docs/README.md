# Hotelbeds

Everything OBLIX relies on about Hotelbeds, and where each fact came from. The code in the
folder above follows this file. When a fact changes, update this file and the code in the
same change.

**Status: draft.** The adapter is written but not yet listed in `BUILTIN_MODULES`, so the
running app does not load it. Facts marked "no" under *Confirmed* come from public
Hotelbeds material and still have to be checked against the documentation below.

Saved copies of Hotelbeds documents (PDF, OpenAPI, Postman collections) go in this folder,
next to this file. Never save API keys or secrets here: they belong in the dashboard
(connection > Credentials).

## Documentation links

| Topic | Link | Used for |
|---|---|---|
| Developer portal | _to add_ | |
| Authentication (Api-key, X-Signature) | _to add_ | `../auth.py` |
| Booking API: Availability | _to add_ | `availability` |
| Content API: Hotels | _to add_ | `content` |
| Status / health check | _to add_ | dashboard connection test |
| Error codes | _to add_ | |
| Quotas and rate limits | _to add_ | |
| Certification process | _to add_ | going live |

## Environments

| OBLIX environment | Hotelbeds environment | Base URL | Allowed host | Confirmed |
|---|---|---|---|---|
| sandbox | Test | `https://api.test.hotelbeds.com` | `api.test.hotelbeds.com` | no |
| production | Live | `https://api.hotelbeds.com` | `api.hotelbeds.com` | no |

## Authentication

- OBLIX auth type: `custom` (the adapter signs each request itself).
- Credentials per connection: `api_key`, `secret`.
- Headers on every request:
  - `Api-key: <api_key>`
  - `X-Signature: <hex SHA-256 of api_key + secret + Unix time in seconds>`

Confirmed: no. Code: `../auth.py`.

## Operation mapping

| OBLIX operation | Hotelbeds API | Method and path | Client sends | Code | Confirmed |
|---|---|---|---|---|---|
| `availability` | Booking API, Availability | `POST /hotel-api/1.0/hotels` | the Hotelbeds JSON body | `../operations/availability.py` | no |
| `content` | Content API, Hotels | `GET /hotel-content-api/1.0/hotels` | query parameters as a flat JSON object | `../operations/content.py` | no |
| connection test | Status | `GET /hotel-api/1.0/status` | nothing | `../adapter.py` | no |

- Clients send and receive the Hotelbeds format; OBLIX does not translate it.
- OBLIX asks for JSON (`Accept: application/json`) and rejects any other response type.

## Limits and quotas

To fill in from the documentation:

- Requests per second and per day, for test and for live keys.
- Largest page for the content call (`from` / `to`) and the response size. OBLIX rejects
  supplier responses over 10 MB (`supplier_max_response_bytes`).
- How long a signature stays valid.
- Which status code a quota error uses. OBLIX reports 401 and 403 as an authentication
  failure, so a quota error on 403 would be reported wrongly.

## Open questions

- Is one API key valid for both the Booking API and the Content API?
- Which Content API resources are needed besides `hotels`: hotel details, destinations,
  countries, the type lists (facilities, boards, room types)?
- Does Hotelbeds require the OBLIX server's outbound IP address to be whitelisted?
- Does the status call count against the daily quota?

## Verification log

| Date | Checked | Result |
|---|---|---|
| | | |
