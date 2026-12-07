# Supplier adapters

This folder has one subfolder per supplier. This file explains how to add a new supplier,
from the first facts to the first live call. It follows the pattern of the adapters
already here (Hotelbeds to eLong). `docs/GUIDE.md` covers the same dashboard steps
from an admin's side (`docs/*` is in `.gitignore`, so the guide is not in Git).

```
suppliers/<folder>/
  adapter.py         contract (auth, credentials, settings, operations), routing, connection test
  auth.py            tokens or request signing, when the supplier has its own scheme
  request.py         the call every operation makes: body check, credentials in, errors out
  operations/        one module per OBLIX operation: SPEC (default path) and run()
    availability.py
    content.py
  docs/README.md     where each fact comes from, request format, errors, limits, verification log
```

`mock/` is the exception: a single file, loaded only outside production.

## The steps

| # | Step | Where |
|---|---|---|
| 1 | Collect the facts | the source integration, the supplier's docs |
| 2 | Choose the slug | |
| 3 | Write the adapter and its README | `suppliers/<folder>/` |
| 4 | Register it | `../registry.py` `BUILTIN_MODULES` |
| 5 | Tests, lint, types | `backend/tests/test_<folder>_adapter.py` |
| 6 | Postman and Playground | `postman/`, `frontend/src/features/playground/` |
| 7 | Live check with real credentials | local backend |
| 8 | Deploy, then set up in the dashboard | server, dashboard |
| 9 | The caller, if it runs through OBLIX | cache-rate-supplier |

The checklist at the end lists the same steps as boxes to tick.

## 1. Collect the facts first

Most suppliers already have a working integration elsewhere:
cache-rate-supplier's `rateUpdate/<supplier>_rate.py` for availability, and formatting_api
for content. Take the facts from there and from the supplier's docs, and write each fact
with its source in the adapter's `docs/README.md`.

Find out:

- **Base URL and hosts:** production and sandbox; a separate host for tokens or content.
- **Authentication:** the auth type, the credential keys, and how a wrong credential is
  answered (HTTP status, error code, text).
- **Settings per connection:** non-secret values that differ per client account (for
  example TravelgateX's access code). These become `AuthSetting`s.
- **Network:** IP whitelist; IPv4 only (Travelrobot refuses the server over IPv6).
- **Request and answer format:** JSON, XML or form; where the credentials go (header,
  body, form field); defaults the source always sends.
- **Limits:** hotels per call, answer size, time per call, calls at the same time.
- **Errors:** which ones come inside HTTP 200, which mean wrong credentials, which are
  temporary (rate limit, overloaded), and which are about the request itself.

## 2. Choose the slug

- Letters, digits and `-`. The case is kept as written and matched ignoring case
  (`eLonghotel` = `elonghotel` in client URLs, adapters and duplicates). It must equal the
  supplier's slug in the dashboard, and it appears in client URLs:
  `/connections/<slug>/availability`.
- Use the name the caller already uses, with its case: the slug of
  `travelrobothotel_rate.py` is `travelrobothotel`, of `eLonghotel_rate.py` `eLonghotel`.
  cache-rate-supplier finds the connection by this name, and names the client's JSON
  folder after it.
- A supplier reached through an aggregator gets the aggregator as a suffix: Stuba through
  TravelgateX is `stuba-tgx`. The plain `stuba` stays free for Stuba's own API.
- The folder is the slug in lower case with `-` written as `_` (`stuba_tgx`, `elonghotel`).
- Slug and code cannot be changed in the dashboard. Renaming later needs an Alembic data
  migration (see `20261203_0013_stuba_tgx_slug.py`).

## 3. Write the adapter

### adapter.py: the contract

| Field | What to put |
|---|---|
| `slug`, `display_name` | step 2 |
| `auth_types` | The first one is the default. `CUSTOM` when the adapter signs requests itself (most suppliers here) |
| `credentials` | `CredentialRequirement(key, CredentialType, label)` for every secret the adapter reads |
| `auth_settings` | `AuthSetting(key, label, required=..., pattern=..., default=...)` for non-secret per-connection values. A required one is asked when a connection is created, and a call without it fails with `CREDENTIAL_CONFIGURATION_ERROR` |
| `operations` | `SupplierOperation.AVAILABILITY: availability.SPEC`, and the same for content |
| `notes` | Base URL, allowed hosts, timeout advice, what the client sends: shown in the dashboard |
| `ipv4_only` | `True` only when the supplier whitelists the server's IPv4 address |

Then add `op_availability` / `op_content` (each calls its `operations/` module), and
`test_connection`. The connection test makes one cheap real call that proves the
credentials (a new token, or content for one hotel), and returns a sentence saying what
was proved.

### auth.py

- Tokens are cached in memory per connection and credentials (key: `profile_id` plus a
  hash of the credentials and base URL, as in `travelrobothotel/auth.py` and
  `paximumhotel/auth.py`), so a credential change gets a new token. Renew before the
  supplier's lifetime ends. Get one new token when a call answers "invalid token", and
  only one.
- Never log a token or a secret, and never return them in `data`.

### request.py

- **The client sends the supplier's own body.** OBLIX does not translate between
  suppliers. Check the shape (for example exactly `{"filter": {...}}`) and refuse anything
  else with `VALIDATION_ERROR` before any call.
- **OBLIX adds the credentials and the defaults** the source always sends, and the
  client's own values win over the defaults. A body that carries credentials or a token
  is refused.
- **Check the fields the supplier cannot work without** (for example Restel's `hotel`).
  Then a missing field is a clear `VALIDATION_ERROR` and no supplier call, not a
  supplier error hidden in a successful answer.
- XML: build it with `base/xml_body.dict_to_xml` (names checked, values escaped) and read
  answers with `parse_xml_body`. JSON: `parse_json_body`.
- `http.request(..., idempotent=True)` only for reads (availability, content).

### operations/

One module per operation: `SPEC = OperationSpec(default_path, http_method, content_type)`
and `async def run(connection, payload, http)`. The module docstring shows an example
body. A connection can override the path in the dashboard (Endpoints), so read the URL
from `connection.endpoint(operation).url` and do not build it yourself.

### docs/README.md

Use the same sections as the existing adapters: Sources, Environment, Authentication,
Request format (one subsection per operation, with an example body), Calling OBLIX (curl),
Errors (supplier answer → OBLIX error), Limits, Open questions, Verification log (date,
what was checked, result). When a fact changes, update this file and the code in the same
change.

### Rules

- Use only the `http` passed in. It applies allowed hosts, timeouts, retries, the size
  limit and the logs. Do not create your own `httpx` client.
- Read secrets only from `connection.secrets`. Keep no per-client state, except a token
  cache keyed by connection and credentials.
- Change `base/` only when every adapter can use the change (as DOTW's DOCTYPE support in
  `xml_body.py`), with its own tests.

### Register it

Add `"app.supplier_adapters.suppliers.<folder>.adapter"` to `BUILTIN_MODULES` in
`../registry.py`, in the same change. Only registered adapters are loaded.

## 4. Errors: what each supplier answer becomes

Clients act on the OBLIX error code. cache-rate-supplier **stops the whole run** on
`SUPPLIER_AUTH_FAILED`, and asks again when `details.retryable` is true. So the mapping
matters.

| Supplier answer | Raise | Client sees |
|---|---|---|
| Wrong credentials, for certain | `SupplierAuthError` (with `supplier_code`) | `SUPPLIER_AUTH_FAILED`, not retryable |
| HTTP 401 / 403 | `check_response` does it | `SUPPLIER_AUTH_FAILED` |
| An IP not whitelisted (often 403) | `SupplierAuthError` with a message that says so | `SUPPLIER_AUTH_FAILED` |
| Rate limit or "try later" inside HTTP 200 | `SupplierApiError(supplier_status=RATE_LIMIT_STATUS or UNAVAILABLE_STATUS)` | `SUPPLIER_API_ERROR`, retryable |
| HTTP 429, 500, 502-504, Cloudflare 520-524 | `check_response` / `http_error` | `SUPPLIER_API_ERROR`, retryable |
| Error about the request (bad date, too many hotels) | return the answer as it is, or `SupplierApiError` | `success` with the supplier's error in `data`, or `SUPPLIER_API_ERROR` |
| Answer over the size limit | `http` does it | `SUPPLIER_RESPONSE_TOO_LARGE`: send fewer hotels |
| No answer in time | `http` does it | `SUPPLIER_TIMEOUT` |

**An "unauthorised" answer is not always about the credentials.** Travelrobot answers
GE0001 "Unauthorised access" now and then for credentials that work (18 among 4,586
searches on 2026-12-05). Its adapter calls that an authentication failure only when the
same credentials got no token in the last 120 minutes; otherwise it is retryable. Before
mapping an error to `SupplierAuthError`, check the source's retry logic: when the source
tries a refused login several times, the supplier's refusals are not reliable.

## 5. Tests

`backend/tests/test_<folder>_adapter.py`, with `FakeHttp` from `tests/fakes.py` (it
records each call and replays queued answers). Look at `test_travelrobothotel_adapter.py`
for a complete set. Cover:

- the contract is registered: slug, credential keys, default paths, `ipv4_only`;
- the body sent: credentials and defaults added, client values win, the URL and method;
- bodies refused before any call: wrong shape, credentials sent by the client, required
  field missing;
- tokens: reused, renewed when old, renewed once on "invalid token", per credentials;
- wrong credentials → `SupplierAuthError`; temporary errors → retryable;
- supplier errors about the request reach the client as they are;
- the connection test: success and wrong credentials.

Then, in `backend/`:

```bash
ruff check app tests && ruff format --check app tests && mypy app && pytest
```

`backend/tests/*` is in `.gitignore`: test files stay on the machine where they were
written.

## 6. Postman and Playground

- `postman/Oblix.postman_collection.json`: a folder named `<Display name> (<slug>)` with
  an `availability` and a `content` request: the example bodies from the README, URL
  `{{baseUrl}}/api/v1/connections/<slug>/<operation>`, and the notes (date format, hotels
  per call) as the request description.
- `frontend/src/features/playground/templates.ts`: an entry in `SUPPLIERS` that builds the
  same bodies from the form (hotel ids, dates, rooms, adults). Set `single: true` when the
  supplier takes one hotel per call.
- `frontend/src/features/playground/summaryReaders.ts`: a reader for the availability
  answer (hotels, offers, board, price, currency), using the same board rules as
  cache-rate-supplier's `<supplier>_rate.py`. Then the Summary gives the same minimums as
  the rate files.
- In `frontend/`: `npm run lint && npm run typecheck`.

## 7. Live check

With the backend running locally and real credentials in a connection:

1. Run the connection test.
2. Call availability with a few real hotel codes (`s_<slug>_master`), then with the
   largest batch the caller will send: check the time and the size of the answer.
3. Call content for one hotel.
4. Run the connection test once with a made-up password: it must answer
   `SUPPLIER_AUTH_FAILED` with a clear message. Once only: some suppliers lock an account
   after several failed logins.

Write each result in the Verification log of the adapter's README.

## 8. Deploy, then set up in the dashboard

Server: `git pull`; `pip install -r requirements.txt` and `alembic upgrade head` when they
changed; restart `oblix-backend`. When the Playground changed: `npm run build` in
`frontend/`, then restart `oblix-frontend`. Until the backend restarts, **Suppliers**
shows the adapter as "Not installed".

Dashboard, once per supplier:

1. **Suppliers → New supplier:** code (upper case), name, slug = the adapter's slug.
2. **Capabilities:** switch on the operations the adapter has, then **Save
   capabilities**. Without this every call answers `OPERATION_NOT_SUPPORTED`, even with
   good credentials.
3. **Allowed hosts:** the API host and the token or content host, if different.

Once per client:

1. **New connection:** environment, `https://` base URL, nationality, required settings.
2. **Supplier authentication**, then **Credentials** (every required key).
3. **Settings:** timeout (90 s for slow suppliers); retries 0 when the client retries
   itself, as cache-rate-supplier does.
4. **Readiness** shows ready; **Run connection test** passes.
5. A token with `ops:availability` / `ops:content` in the connection's environment.
6. The first call shows in **Live traffic**.

When the supplier whitelists IP addresses, send it the server's IPv4 address before the
first call.

## 9. The caller (cache-rate-supplier)

For rate runs through OBLIX (`rate.py <supplier> --client <CODE>`):

- `rateUpdate/<supplier>_rate.py` has `CLIENT_RUNS = True` and its `oblix_*` code: the
  same body as its own request, without the credentials.
- `OBLIX_SUPPLIER = "<slug>"` in that file when OBLIX's name differs from the file's
  (`stuba_rate.py` → `stuba-tgx`).
- Its `.env` has `OBLIX_TOKEN_<CLIENT>` for each client.

## Checklist

- [ ] Facts collected, each with its source, in `docs/README.md`
- [ ] Slug chosen (caller's name; `-tgx` for an aggregator)
- [ ] `adapter.py`, `auth.py`, `request.py`, `operations/`, `docs/README.md`
- [ ] Wrong-credential and temporary errors mapped as in section 4
- [ ] Listed in `BUILTIN_MODULES`
- [ ] Tests; ruff, mypy, pytest pass
- [ ] Postman folder, Playground template and summary reader; lint and typecheck pass
- [ ] Live check written in the Verification log
- [ ] Deployed, backend restarted
- [ ] Supplier created, capabilities on, allowed hosts added
- [ ] Connection, credentials, readiness, connection test, token, first call in Live traffic
- [ ] cache-rate-supplier file set for client runs, if needed
