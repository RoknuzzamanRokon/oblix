# OBLIX — Status

Last updated: 2026-11-25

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

## In progress
- —

## Next
- T23 First real supplier adapter (TBO)
- T26 MVP verification + v0.1.0

## Blocked
- T23 First real supplier adapter (TBO)
- T26 MVP verification + v0.1.0 — needs TBO API documentation and sandbox credentials.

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
| T26 | MVP verification + v0.1.0 | todo |
