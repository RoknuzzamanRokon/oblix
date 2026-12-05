# OBLIX — Status

Last updated: 2026-11-28 — MVP release candidate `v0.1.0-rc.1` + UI rebuild and live traffic

## Completed
- T01 Repository init + project docs
- T02 Backend skeleton — FastAPI, config, redacted JSON logging, error envelope, request id, health (11 tests)
- T03 Database foundation — SQLAlchemy 2, UTC type, SQLite FK/WAL pragmas, Alembic baseline, per-test migrated DB, models-vs-migrations check
- T04 Frontend skeleton — Next.js 16 + TS + Tailwind 4, dashboard shell, /api rewrite proxy, apiFetch, system status card
- T05 Admin identity — admin/role/permission/session models (migration 0002), RBAC catalogue + sync, Argon2id, `create-admin` CLI (25 tests)
- T06 Admin auth + RBAC — login/logout/me, server-side sessions (hashed, idle + absolute expiry), CSRF on unsafe methods, account lockout, IP rate limit, `require_permission` (38 tests)
- T07 Audit log — append-only `audit_logs` (migration 0003), sanitized metadata, login/logout audited, `GET /admin/audit-logs` with filters + pagination (44 tests)
- T08 Frontend login — login page, AuthProvider (`/me`), CSRF header in `apiFetch`, proxy redirect, permission-filtered sidebar, sign out; verified end-to-end through the Next.js proxy
- T09 Clients API — `clients` table (migration 0004), list/search/filter/paginate, create, get, patch, status; immutable code; audited (52 tests)
- T10 Suppliers API — suppliers, capabilities, allowed hosts (migration 0005), immutable code/slug, SSRF host validation, audited (81 tests)
- T11 Clients & Suppliers UI — list (search, status filter, pagination), create modal, detail/edit pages, capabilities and allowed-hosts editors; UI primitives
- T12 Client API tokens — `client_api_tokens` (migration 0006), HMAC-SHA256 with pepper, env-bound, scopes, default 365-day expiry, show-once raw token, revoke, rotate, audited (90 tests)
- T13 Client token auth — `CurrentClient` dependency, `require_scope`, `GET /api/v1/client/me`; invalid/expired/revoked/disabled/scope/env-forgery tests (108 tests)
- T14 Connection profiles — `supplier_api_profiles` (migration 0007), per-client codes, environments, priority, portable single default, testing/disabled statuses, selection rules, isolation tests (120 tests)
- T15 Encryption — AES-256-GCM keyring (env or secret file), versioned blobs, AAD binding to profile+key, rotation support, startup checks (140 tests)
- T16 Credential vault — `supplier_credentials` (migration 0008), write-only values, masked listing, audited set/remove, `load_secrets()` for required keys only, cross-profile ciphertext rejection, `reencrypt-credentials` CLI (154 tests)
- T17 Adapter framework — contracts (auth types, required credentials, operations), `ResolvedConnection`, auth strategies incl. cached OAuth2, base adapter with passthrough + safe error mapping, registry, `GET /admin/adapters` (170 tests)
- T18 Endpoint + auth config — profile `base_url`, endpoint overrides, auth config per adapter contract (no secrets), OAuth2 token endpoint, SSRF validation of every URL/path, readiness report, required/missing credentials (189 tests)
- T19 Resolver + executor — client-scoped resolution (scope, supplier status, env from token, capability), decrypt only required keys, SSRF-guarded HTTPX client with idempotent-only retries, sanitized errors (203 tests)
- T20 Client connection APIs — `GET /client/connections`, `GET /client/connections/{supplier}`, `POST /connections/{supplier}/{operation}` with normalized envelope, scope checks, body-size limit, booking/cancel `Idempotency-Key` (210 tests)
- T21 Mock supplier + E2E — `mock` adapter (dev only), `scripts/mock_supplier.py`, `demo_seed.py`, `example_client.py`; E2E isolation suite through admin + client APIs; live HTTP run verified (XCLIENT→XA, YCLIENT→YA, no secrets in logs) (215 tests)
- T22 Connection tests — `connection_test_logs` (migration 0010), `POST /admin/profiles/{id}/test` (active or testing profiles), sanitized result, history endpoint, audited (221 tests)
- T24 Connections dashboard — list with filters, create modal, detail page (settings + set default, write-only credential form with masked list, auth config, endpoint overrides, readiness, connection tests); client detail shows its connections
- T25 Tokens / audit / overview — `GET /admin/dashboard`, overview cards, tokens page (issue with scopes + expiry, show-once modal, revoke, rotate), client token section, audit log viewer, administrators & roles page (222 tests)
- T26 MVP verification — fresh-clone setup test (found and fixed `.env` leaking into tests), MySQL DDL rendered for all 18 tables, live end-to-end run with the mock supplier, docs/API.md and docs/DATABASE.md
- U1–U6 UI rebuild from the approved mockups — dark design tokens, shell (sidebar counts, breadcrumbs, command palette), overview, clients, suppliers, connections (resolution path, write-only credentials dialog), tokens, audit log, administrators; list APIs return the extra facts the screens need (usage, readiness, last test, adapter state, token status filter)
- U7 Live traffic — `client_request_logs` (migration 0011) written on every client API call (call facts only), `GET /admin/clients/{id}/traffic`, animated `/traffic` page, `prune-request-logs` CLI (232 tests)
- U8 Verification — backend tests, ruff, mypy; frontend lint, typecheck, build; 28-check smoke run through the Next.js proxy with the mock supplier (seed, client calls, traffic, every page)
- Supplier error details — every supplier error carries `details.retryable`, the supplier's status (rate limits inside HTTP 200 answers as 429, temporary failures as 503), `supplier_code` and a scrubbed 300-character `supplier_message`; failed calls keep `supplier_status` in the traffic log; supplier answers up to 30 MB, counted while they are read (a larger one stops the read and answers `SUPPLIER_RESPONSE_TOO_LARGE`)
- Playground — `/playground` sends availability or content to any supplier with a client token, exactly as a client does (same-origin, bearer token, no cookie); bodies from the Postman examples, editable; Python and curl snippets of the same request; response as JSON or rebuilt XML, first 1 MB shown, Download for all; for availability a Summary (hotels with rates, offers, room types, boards, Room only and Bed & breakfast min / max per currency and per hotel), read for all 16 suppliers with cache-rate-supplier's board rules
- Connection nationality — `supplier_api_profiles.nationality` (migration 0012, nullable ISO 3166-1 alpha-2, stored upper case): the guest nationality / residency a client searches with at a supplier, set in the dashboard (create modal, Settings card, shown on the detail page), audited, returned by `GET /client/connections` and `/client/connections/{supplier}`; OBLIX never adds it to a supplier request. New profiles default to timeout 90 s and no retries
- Stuba-TGX — the Stuba adapter goes through TravelgateX, so its slug is `stuba-tgx` (migration 0013 renamed the row); `stuba` is kept for Stuba's direct API
- Required connection settings — an adapter describes its auth_config keys (`AuthSetting`: label, required, format, default). Required ones have no default: asked in the create modal (`auth_config` on `POST /admin/profiles`, refused without them), checked on save, a readiness problem when missing, and a `CREDENTIAL_CONFIGURATION_ERROR` before any call. Stuba-TGX requires TGX access and TGX client; migration 0014 wrote the former defaults into existing connections

## In progress
- —

## Next
- T23 TBO adapter as soon as the API documentation and sandbox credentials arrive, then tag `v0.1.0`
- Phase 11: more suppliers and operations
- Visual review of the rebuilt UI in a browser (no browser in the build VM)
- Schedule `prune-request-logs` daily on the server (7 days for clients with large search runs)
- Phase 12: MySQL rehearsal, backups, key-rotation drill, HTTPS deployment (Linux), monitoring,
  load tests, security review; move rate limiter and idempotency store to Redis/DB before
  running more than one backend instance

## Blocked
- T23 First real supplier adapter (TBO) — needs (1) which TBO API: TBO Holidays Hotel API or
  Travel Boutique Online (Authenticate → TokenId), (2) API documentation, (3) sandbox
  credentials. Everything else is ready: supplier `TBO`, allowed hosts, profiles, credentials.

## Full task list
| # | Task | Status |
|---|------|--------|
| T01 | Repo init + project docs | done |
| T02 | Backend skeleton | done |
| T03 | Database foundation | done |
| T04 | Frontend skeleton | done |
| T05 | Admin identity models + seed | done |
| T06 | Admin auth + RBAC | done |
| T07 | Audit log service | done |
| T08 | Frontend login + protected layout | done |
| T09 | Clients CRUD API | done |
| T10 | Suppliers + capabilities + allowed hosts | done |
| T11 | Clients & Suppliers UI | done |
| T12 | Client API tokens | done |
| T13 | Client token auth + /client/me | done |
| T14 | Connection profiles | done |
| T15 | Encryption service (AES-256-GCM keyring) | done |
| T16 | Credential vault API | done |
| T17 | Adapter registry + base classes | done |
| T18 | Endpoint + auth configuration | done |
| T19 | Connection resolver + HTTPX executor | done |
| T20 | Client connection APIs | done |
| T21 | Mock supplier + E2E isolation tests | done |
| T22 | Connection test endpoint + logs | done |
| T23 | First real supplier adapter (TBO) | blocked |
| T24 | Dashboard: connections/credentials/endpoints | done |
| T25 | Dashboard: tokens/audit/overview | done |
| T26 | MVP verification + v0.1.0 | done (rc.1; final tag after T23) |
| U1–U6 | UI rebuild from mockups | done |
| U7 | Live traffic (request logs + page) | done |
| U8 | UI + traffic verification | done |

## MVP Definition of Done (blueprint section 21)
| Item | Status | Evidence |
|---|---|---|
| Admin can create a client and supplier | ✅ | `tests/test_clients.py`, `tests/test_suppliers.py`, UI pages |
| Admin can create a connection profile | ✅ | `tests/test_profiles.py`, `/connections` |
| Encrypted credentials + endpoint configuration | ✅ | `tests/test_credentials.py`, `tests/test_connection_config.py` |
| Create and revoke client API tokens | ✅ | `tests/test_tokens_admin.py`, `/tokens` |
| External Python app authenticates with its token | ✅ | `scripts/example_client.py`, live run |
| OBLIX resolves the correct client-specific profile | ✅ | `tests/test_resolver_executor.py` |
| Adapter uses that profile's credentials | ✅ | `tests/test_e2e_isolation.py` |
| Two clients on the same supplier stay isolated | ✅ | `tests/test_e2e_isolation.py`, live run (XA vs YA) |
| Secrets not exposed in API responses or logs | ✅ | redaction, audit, E2E leak checks |
| First supplier operation works against a test environment | ✅ mock / ⏳ TBO | mock supplier adapter; TBO blocked (T23) |
| SQLite migrations, tests, local setup instructions | ✅ | fresh-clone run: 222 tests pass |
| Structure supports MySQL later | ✅ | `alembic upgrade head --sql` for MySQL renders all tables |
