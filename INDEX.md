# OBLIX — Project Index

Map of modules and important files. Updated with every task.

## Root
| Path | Purpose |
|------|---------|
| `README.md` | Overview and entry point |
| `STATUS.md` | Completed / in-progress / blocked / next tasks |
| `DEPLOY.md` | Server setup (systemd, nginx, certbot, cron) and the commands to run after every code change |
| `docs/ARCHITECTURE.md` | System architecture and module boundaries |
| `docs/DECISIONS.md` | Architecture decision records (ADR) |
| `docs/SECURITY.md` | Security controls and secret handling rules |
| `docs/GUIDE.md` | How to add clients and suppliers, issue tokens, call the API, write an adapter |
| `docs/API.md` | Endpoint reference, envelopes, error codes, Python example |
| `docs/DATABASE.md` | Tables, portability rules, MySQL migration checklist |
| `docs/DEVELOPMENT_WORKFLOW.md` | Branching, commits, testing rules |

## Backend (`backend/`)
| Path | Purpose |
|------|---------|
| `backend/README.md` | Backend setup, run and check commands |
| `backend/pyproject.toml` | Ruff, mypy, pytest configuration |
| `backend/requirements*.txt` | Pinned runtime / dev dependencies |
| `backend/.env.example` | Environment variable template (no real values) |
| `app/main.py` | `create_app()` factory: logging, middleware, error handlers, routers |
| `app/core/config.py` | `Settings` (pydantic-settings, `OBLIX_` prefix) + `get_settings()` |
| `app/core/redaction.py` | `redact()` / `redact_text()` — secret masking for logs, errors, audit |
| `app/core/logging.py` | JSON/text log formatters + mandatory `RedactionFilter` |
| `app/core/errors.py` | `ErrorCode`, `OblixError`, standard error envelope + handlers |
| `app/core/context.py` | Request-scoped context vars (request id) |
| `app/core/permissions.py` | RBAC catalogue: `Perm` enum + built-in role grants |
| `app/core/security.py` | Argon2id password hashing, strength rules, random secrets, constant-time compare |
| `app/core/rate_limit.py` | In-memory sliding-window limiter (single instance) |
| `app/core/request_info.py` | `client_ip()` (trusted-proxy aware), `user_agent()` |
| `app/services/auth_service.py` | Login (lockout), session issue/validate (idle + absolute expiry), CSRF, logout |
| `app/api/deps.py` | `DbSession`, `CurrentAdmin`, `require_permission(...)`, `CurrentClient`, `require_scope(...)` |
| `app/api/v1/admin/router.py` | `/api/v1/admin` router |
| `app/api/v1/admin/auth.py` | `POST /admin/auth/login`, `POST /admin/auth/logout`, `GET /admin/auth/me` |
| `app/api/v1/admin/admins.py` | `GET /admin/admins`, `GET /admin/roles` (admins.read) |
| `app/schemas/auth.py` | Auth/admin request and response models |
| `app/db/models/audit.py` | `AuditLog` (append-only) |
| `app/services/audit_service.py` | `record()` (joins caller transaction), `AuditAction`, metadata sanitizer |
| `app/repositories/audit_repository.py` | Filtered, paginated audit search |
| `app/api/v1/admin/audit.py` | `GET /admin/audit-logs` (audit.read) |
| `app/schemas/common.py` | `Page[T]`, `PageParams`, `UpperCode`, `Name` |
| `app/schemas/audit.py` | `AuditLogOut` |
| `app/db/models/client.py` | `Client` (code immutable, status active/suspended/disabled) |
| `app/repositories/client_repository.py` | Client search (escaped `icontains`), lookups |
| `app/services/client_service.py` | Create / update / status with audit; `client_list_items()` usage counts |
| `app/services/changes.py` | `apply_changes()` — PATCH helper returning a from/to diff for audit |
| `app/schemas/client.py` | Client request/response models |
| `app/api/v1/admin/clients.py` | `GET/POST /admin/clients` (rows with usage counts), `GET/PATCH /admin/clients/{id}`, `GET /admin/clients/{id}/traffic` |
| `app/api/v1/admin/traffic.py` | `GET /admin/traffic` — live traffic for all clients, or one with `client_id` |
| `app/core/operations.py` | `SupplierOperation` enum, `IDEMPOTENT_OPERATIONS` |
| `app/core/url_safety.py` | SSRF helpers: allowed-host normalisation, base-URL validation, public-IP check |
| `app/db/models/supplier.py` | `Supplier`, `SupplierCapability`, `SupplierAllowedHost` |
| `app/repositories/supplier_repository.py` | Supplier search / lookups (code, slug) |
| `app/services/supplier_service.py` | Create / update / replace capabilities / replace allowed hosts, audited; `supplier_list_items()` adapter + usage facts |
| `app/schemas/supplier.py` | Supplier request/response models |
| `app/api/v1/admin/suppliers.py` | `GET/POST /admin/suppliers`, `GET/PATCH /{id}`, `PUT /{id}/capabilities`, `PUT /{id}/allowed-hosts` |
| `app/core/encryption.py` | AES-256-GCM `encrypt()`/`decrypt()`, versioned `Keyring`, `credential_aad()` |
| `app/core/tokens.py` | Client token format `oblix_<env>_<prefix>_<secret>`, generation, HMAC-SHA256 hashing |
| `app/db/models/token.py` | `ClientApiToken` (hash only, env, scopes, expiry, revoke, rotation link) |
| `app/repositories/token_repository.py` | Token lookup by hash, filtered listing |
| `app/services/token_service.py` | Create / revoke / rotate (audited), `token_out()` |
| `app/schemas/token.py` | Token request/response models (`TokenCreated.raw_token` shown once) |
| `app/api/v1/admin/tokens.py` | `GET /admin/tokens` (status, search, env, client filters), `GET/POST /admin/clients/{id}/tokens`, `POST /admin/tokens/{id}/revoke|rotate` |
| `app/services/client_auth_service.py` | Bearer token auth → `ClientContext` (client, token, env, scopes); status/expiry/revocation checks |
| `app/api/v1/client/router.py` | Client routers (`/client/*` and `/connections/*`) |
| `app/api/v1/client/me.py` | `GET /api/v1/client/me` |
| `app/schemas/client_api.py` | Client-facing response models |
| `app/db/models/profile.py` | `SupplierApiProfile` (client + supplier + environment, `default_key` uniqueness; `nationality` stored for the client, never sent by OBLIX) |
| `app/repositories/profile_repository.py` | Profile search; `candidates()` scoped by client_id (tenant boundary) |
| `app/services/profile_service.py` | Create / update / set-default (audited); `choose_profile()` selection rules; `profile_list_items()` readiness + last test |
| `app/schemas/profile.py` | Profile request/response models; `country_code()` checks `nationality` (two letters, upper case; empty clears on update) |
| `app/api/v1/admin/profiles.py` | `GET/POST /admin/profiles`, `GET/PATCH /{id}`, `POST /{id}/set-default` |
| `app/db/models/credential.py` | `SupplierCredential` (ciphertext + key version, per profile/key) |
| `app/repositories/credential_repository.py` | Credential row queries |
| `app/services/credential_service.py` | Encrypt-on-write upsert/remove (audited), masked listing, `load_secrets()` → `SecretBag`, `reencrypt_all()` |
| `app/schemas/credential.py` | Write-only `SecretStr` inputs, masked status outputs |
| `app/api/v1/admin/credentials.py` | `GET/PUT /admin/profiles/{id}/credentials` |
| `app/core/secret_bag.py` | `SecretBag` — decrypted secrets mapping with redacted repr |
| `app/supplier_adapters/base/contract.py` | `AdapterContract`, `AuthType`, `CredentialRequirement`, `AuthSetting` (described auth_config key; required ones have no default), `OperationSpec` |
| `app/supplier_adapters/base/connection.py` | `ResolvedConnection`, `EndpointConfig` (what an adapter receives) |
| `app/supplier_adapters/base/auth.py` | Auth strategies: none, basic, api_key, bearer, OAuth2 client credentials (cached) |
| `app/supplier_adapters/base/adapter.py` | `SupplierAdapter` base (`execute`, `passthrough`, `test_connection`), `check_response()` |
| `app/supplier_adapters/base/http.py` | `SupplierHttp` protocol used by adapters |
| `app/supplier_adapters/base/exceptions.py` | `SupplierAuthError`, `SupplierTimeoutError`, `SupplierApiError`, `SupplierResponseTooLargeError` |
| `app/supplier_adapters/registry.py` | Adapter registry by slug, `BUILTIN_MODULES` |
| `app/supplier_adapters/suppliers/mock/` | Mock supplier adapter (non-production only) |
| `app/supplier_adapters/suppliers/` | Concrete supplier adapters |
| `app/api/v1/admin/adapters.py` | `GET /admin/adapters` (contracts) |
| `app/db/models/connection_config.py` | `SupplierEndpointConfig` (per-operation overrides), `SupplierAuthConfig` (non-secret) |
| `app/connection_manager/endpoint_loader.py` | Effective endpoints = adapter defaults + overrides; base URL / path SSRF validation |
| `app/services/connection_config_service.py` | Endpoint overrides, auth config validation (`checked_auth_config`, shared with profile create), readiness report |
| `app/schemas/connection_config.py` | Endpoint / auth / readiness models |
| `app/api/v1/admin/connection_config.py` | `GET/PUT /admin/profiles/{id}/endpoints`, `GET/PUT /{id}/auth`, `GET /{id}/readiness` |
| `app/connection_manager/resolver.py` | `ConnectionResolver`: token client → supplier → own profile → capability → endpoints → required secrets → `ResolvedConnection` |
| `app/connection_manager/http_client.py` | `SupplierHttpClient`: allowed hosts, https, DNS/private-IP block, no redirects, timeouts, idempotent retries, answer size limit (read as a stream), safe logs |
| `app/connection_manager/executor.py` | `execute()` — runs adapter operation, sanitises unexpected failures |
| `app/core/idempotency.py` | In-memory `Idempotency-Key` store for booking/cancel (single instance) |
| `app/services/client_connection_service.py` | Client-safe connection listing / selected connection |
| `app/api/v1/client/connections.py` | `GET /client/connections[/{supplier}]`, `POST /connections/{supplier}/{operation}`; every call recorded in `client_request_logs` |
| `app/db/models/connection_test.py` | `ConnectionTestLog` (sanitized results) |
| `app/services/connection_test_service.py` | Runs adapter `test_connection()` for a profile, logs + audits result |
| `app/api/v1/admin/connection_tests.py` | `POST /admin/profiles/{id}/test`, `GET /{id}/tests` |
| `app/services/dashboard_service.py` | Dashboard counts, needs-attention list, connection health, system info |
| `app/db/models/request_log.py` | `ClientRequestLog` — one row per client API call (no payloads or secrets) |
| `app/services/request_log_service.py` | `record()` (best effort), `traffic()` window aggregates for one client or all (per client, route, supplier, client × supplier cell, app, problem), `blocked_at_oblix()`, `prune()` |
| `app/schemas/traffic.py` | Live traffic response models |
| `app/api/v1/admin/dashboard.py` | `GET /admin/dashboard` |
| `app/cli.py` | Management CLI: `generate-secrets`, `sync-rbac`, `create-admin`, `reencrypt-credentials`, `prune-request-logs` |
| `app/db/enums.py` | Status enums stored as VARCHAR |
| `app/db/models/iam.py` | `AdminUser`, `Role`, `Permission`, join tables, `AdminSession` |
| `app/repositories/admin_repository.py` | Admin/role/permission/session queries |
| `app/services/rbac_service.py` | `sync_rbac()` — idempotent DB sync with the catalogue |
| `app/services/admin_service.py` | `create_admin()` with validation |
| `app/middleware/request_context.py` | Request id + safe access log (path only) |
| `app/api/v1/router.py` | `/api/v1` router aggregation |
| `app/api/v1/health.py` | `GET /api/v1/health` (liveness), `GET /api/v1/health/ready` (DB) |
| `app/db/base.py` | `Base` (naming convention), `UTCDateTime`, `BigIntType`, `IntPK`, `TimestampMixin`, `utcnow()` |
| `app/db/session.py` | `build_engine()` (SQLite PRAGMAs: foreign_keys, WAL, busy_timeout), `get_db()` dependency |
| `app/db/models/__init__.py` | Imports every model so Alembic sees all tables |
| `alembic.ini`, `alembic/env.py` | Migrations; URL from settings; batch mode on SQLite |
| `alembic/versions/` | Migration scripts (`0001` baseline, `0002` admin identity, `0003` audit logs, `0004` clients, `0005` suppliers, `0006` client api tokens, `0007` connection profiles, `0008` supplier credentials, `0009` endpoint/auth config + profile base_url, `0010` connection test logs, `0011` client request logs, `0012` profile nationality, `0013` stuba renamed stuba-tgx, `0014` stuba-tgx connections keep access/client) |
| `scripts/mock_supplier.py` | Fake supplier API on 127.0.0.1:9100 (Basic auth, agency-specific data) |
| `scripts/demo_seed.py` | Seeds demo supplier/clients/profiles/credentials/tokens through the admin API |
| `scripts/example_client.py` | Example consuming application using a client token |
| `tests/test_e2e_isolation.py` | Admin-API-configured end-to-end tenant isolation + secret-leak checks |
| `tests/conftest.py` | Migrates a template DB once per session; each test gets a fresh copy; app + client fixtures |
| `tests/helpers.py` | `make_admin()`, `login()`, `make_client()`, `make_token()`, `bearer()`, `make_supplier()`, `make_profile()`, `set_credentials()` |
| `tests/fakes.py` | `FakeHttp`, `connection()`, `AcmeAdapter` test adapter (fixture `acme_adapter`) |
| `tests/` | Pytest suite |

## Frontend (`frontend/`)
Dark, Linear-style UI built from the approved mockups (design tokens in `globals.css`).

| Path | Purpose |
|------|---------|
| `frontend/README.md` | Setup, run and check commands |
| `next.config.ts` | `/api/*` rewrite to FastAPI (`OBLIX_BACKEND_URL`, 180 s proxy timeout), security headers |
| `src/proxy.ts` | Optimistic redirect to `/login` when no session cookie (backend still enforces) |
| `src/app/globals.css` | Tailwind v4 `@theme` tokens (surfaces, lines, ink, accent, status), focus, live-dot and row-in animations |
| `src/app/layout.tsx` | Root layout, Inter + JetBrains Mono (fontsource), dark viewport |
| `src/app/login/page.tsx` | Sign-in page |
| `src/app/not-found.tsx` | 404 page |
| `src/app/(dashboard)/layout.tsx` | Dashboard shell (sidebar + content) wrapped in `AuthProvider` |
| `src/app/(dashboard)/page.tsx` | Overview |
| `src/app/(dashboard)/clients/`, `suppliers/`, `connections/` | List + `[id]` detail pages (`?new=1` opens the create dialog) |
| `src/app/(dashboard)/tokens/`, `audit-logs/`, `admins/` | Client tokens, audit log, administrators |
| `src/app/(dashboard)/traffic/` | Live traffic: all clients, or one with `?client=ID` |
| `src/app/(dashboard)/playground/` | Playground: client API calls with a client token |
| `src/components/shell/` | `PageFrame` (breadcrumbs, actions, `Columns`), `CommandPalette` (Cmd/Ctrl+K), `LogoMark` |
| `src/components/Sidebar.tsx` | Navigation with counts, user block, sign out |
| `src/components/Card.tsx`, `PageHeader.tsx`, `StatusPill.tsx` | Card, page title block, `StatusPill`/`Badge`/`Status`/`EnvBadge`/`Chips`/`Dot` |
| `src/components/ui/` | `Button`/`ButtonLink`, `Field`/`TextInput`/`TextArea`/`Select`, `Table`/`Tr`/`TwoLine`, `Segmented`, `FilterSelect`, `SearchInput`, `Switch`, `Modal`, `Pagination`, `Feedback` (banners, skeleton, empty state) |
| `src/features/DashboardOverview.tsx` | Inventory, needs attention, connection health, system, activity |
| `src/features/ActivityFeed.tsx` | Audit-backed activity list (by client or resource) |
| `src/features/clients/` | `ClientsScreen`, `ClientDetail` (connections, tokens, details, summary, activity), `CreateClientModal` |
| `src/features/suppliers/` | `SuppliersScreen`, `SupplierDetail` (capabilities, allowed hosts, adapter contract, usage, details), `CreateSupplierModal` |
| `src/features/connections/` | `ConnectionsScreen` + `ConnectionTable`, `CreateConnectionModal`, `ConnectionDetail` with `ResolutionPath`, `CredentialsCard` (write-only), `EndpointsCard`, `AuthCard`, `SettingsCard`, `NationalityField` (create modal and Settings), `AuthSettingsFields` (adapter settings in the create modal and AuthCard), `ReadinessCard`, `TestsCard` |
| `src/features/tokens/` | `TokensScreen`, `TokenTable` + `useTokenActions` (rotate/revoke), `CreateTokenModal`, `RawTokenModal` (show-once) |
| `src/features/audit/AuditScreen.tsx` | Filterable audit log with expandable rows |
| `src/features/admins/AdminsScreen.tsx` | Administrators and role permission matrix |
| `src/features/traffic/LiveTraffic.tsx` | Live traffic page: scope and environment, 2.5 s polling, pause with held-back count, live filters |
| `src/features/traffic/FlowDiagram.tsx` | Request flow: SVG wires and animated calls (client/app → OBLIX → route), reduced motion |
| `src/features/traffic/TrafficPanels.tsx` | KPIs and stacked calls chart, clients table, client × supplier matrix, routes table, live requests, problems |
| `src/features/traffic/trafficUi.tsx` | Client colors, latency and result tones, badges, share bars, sparklines |
| `src/features/playground/` | `PlaygroundScreen` (token check, supplier/operation, hotel ids, editable body, Send/Cancel), `templates.ts` (each supplier's body, as in the Postman collection), `code.ts` (Python and curl snippets, XML view), `clientCall.ts` (bearer-token fetch, no cookie), `ResponseView`, `summaryReaders.ts` (each supplier's availability answer read into offers, with cache-rate-supplier's RO / BB rules), `summary.ts` + `SummaryView` (hotels, offers, room types, boards, RO / BB min and max per currency and per hotel) |
| `src/features/auth/` | `AuthProvider` (`useAuth()`: `admin`, `can()`, `logout()`), `LoginForm`, `RequirePermission`/`NoAccess` |
| `src/lib/api.ts` | `apiFetch()` (JSON, CSRF header on unsafe methods, 401 event) + `ApiError` |
| `src/lib/hooks/useApi.ts` | `useApi()` GET hook, `useDebounced()`, `buildQuery()` |
| `src/lib/format.ts` | UTC parsing, date/time/relative/latency formatting |
| `src/lib/navigation.ts` | Sidebar items, permissions, count keys |
| `src/types/` | Shared API types (`api`, `auth`, `registry`, `connections`, `governance`, `traffic`, `client`) |
