# OBLIX — Project Index

Map of modules and important files. Updated with every task.

## Root
| Path | Purpose |
|------|---------|
| `README.md` | Overview and entry point |
| `STATUS.md` | Completed / in-progress / blocked / next tasks |
| `docs/ARCHITECTURE.md` | System architecture and module boundaries |
| `docs/DECISIONS.md` | Architecture decision records (ADR) |
| `docs/SECURITY.md` | Security controls and secret handling rules |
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
| `app/services/client_service.py` | Create / update / status with audit |
| `app/services/changes.py` | `apply_changes()` — PATCH helper returning a from/to diff for audit |
| `app/schemas/client.py` | Client request/response models |
| `app/api/v1/admin/clients.py` | `GET/POST /admin/clients`, `GET/PATCH /admin/clients/{id}` |
| `app/core/operations.py` | `SupplierOperation` enum, `IDEMPOTENT_OPERATIONS` |
| `app/core/url_safety.py` | SSRF helpers: allowed-host normalisation, base-URL validation, public-IP check |
| `app/db/models/supplier.py` | `Supplier`, `SupplierCapability`, `SupplierAllowedHost` |
| `app/repositories/supplier_repository.py` | Supplier search / lookups (code, slug) |
| `app/services/supplier_service.py` | Create / update / replace capabilities / replace allowed hosts, audited |
| `app/schemas/supplier.py` | Supplier request/response models |
| `app/api/v1/admin/suppliers.py` | `GET/POST /admin/suppliers`, `GET/PATCH /{id}`, `PUT /{id}/capabilities`, `PUT /{id}/allowed-hosts` |
| `app/core/encryption.py` | AES-256-GCM `encrypt()`/`decrypt()`, versioned `Keyring`, `credential_aad()` |
| `app/core/tokens.py` | Client token format `oblix_<env>_<prefix>_<secret>`, generation, HMAC-SHA256 hashing |
| `app/db/models/token.py` | `ClientApiToken` (hash only, env, scopes, expiry, revoke, rotation link) |
| `app/repositories/token_repository.py` | Token lookup by hash, filtered listing |
| `app/services/token_service.py` | Create / revoke / rotate (audited), `token_out()` |
| `app/schemas/token.py` | Token request/response models (`TokenCreated.raw_token` shown once) |
| `app/api/v1/admin/tokens.py` | `GET /admin/tokens`, `GET/POST /admin/clients/{id}/tokens`, `POST /admin/tokens/{id}/revoke|rotate` |
| `app/services/client_auth_service.py` | Bearer token auth → `ClientContext` (client, token, env, scopes); status/expiry/revocation checks |
| `app/api/v1/client/router.py` | Client routers (`/client/*` and `/connections/*`) |
| `app/api/v1/client/me.py` | `GET /api/v1/client/me` |
| `app/schemas/client_api.py` | Client-facing response models |
| `app/db/models/profile.py` | `SupplierApiProfile` (client + supplier + environment, `default_key` uniqueness) |
| `app/repositories/profile_repository.py` | Profile search; `candidates()` scoped by client_id (tenant boundary) |
| `app/services/profile_service.py` | Create / update / set-default (audited); `choose_profile()` selection rules |
| `app/schemas/profile.py` | Profile request/response models |
| `app/api/v1/admin/profiles.py` | `GET/POST /admin/profiles`, `GET/PATCH /{id}`, `POST /{id}/set-default` |
| `app/db/models/credential.py` | `SupplierCredential` (ciphertext + key version, per profile/key) |
| `app/repositories/credential_repository.py` | Credential row queries |
| `app/services/credential_service.py` | Encrypt-on-write upsert/remove (audited), masked listing, `load_secrets()` → `SecretBag`, `reencrypt_all()` |
| `app/schemas/credential.py` | Write-only `SecretStr` inputs, masked status outputs |
| `app/api/v1/admin/credentials.py` | `GET/PUT /admin/profiles/{id}/credentials` |
| `app/core/secret_bag.py` | `SecretBag` — decrypted secrets mapping with redacted repr |
| `app/supplier_adapters/base/contract.py` | `AdapterContract`, `AuthType`, `CredentialRequirement`, `OperationSpec` |
| `app/supplier_adapters/base/connection.py` | `ResolvedConnection`, `EndpointConfig` (what an adapter receives) |
| `app/supplier_adapters/base/auth.py` | Auth strategies: none, basic, api_key, bearer, OAuth2 client credentials (cached) |
| `app/supplier_adapters/base/adapter.py` | `SupplierAdapter` base (`execute`, `passthrough`, `test_connection`), `check_response()` |
| `app/supplier_adapters/base/http.py` | `SupplierHttp` protocol used by adapters |
| `app/supplier_adapters/base/exceptions.py` | `SupplierAuthError`, `SupplierTimeoutError`, `SupplierApiError` |
| `app/supplier_adapters/registry.py` | Adapter registry by slug, `BUILTIN_MODULES` |
| `app/supplier_adapters/suppliers/mock/` | Mock supplier adapter (non-production only) |
| `app/supplier_adapters/suppliers/` | Concrete supplier adapters |
| `app/api/v1/admin/adapters.py` | `GET /admin/adapters` (contracts) |
| `app/db/models/connection_config.py` | `SupplierEndpointConfig` (per-operation overrides), `SupplierAuthConfig` (non-secret) |
| `app/connection_manager/endpoint_loader.py` | Effective endpoints = adapter defaults + overrides; base URL / path SSRF validation |
| `app/services/connection_config_service.py` | Endpoint overrides, auth config validation, readiness report |
| `app/schemas/connection_config.py` | Endpoint / auth / readiness models |
| `app/api/v1/admin/connection_config.py` | `GET/PUT /admin/profiles/{id}/endpoints`, `GET/PUT /{id}/auth`, `GET /{id}/readiness` |
| `app/connection_manager/resolver.py` | `ConnectionResolver`: token client → supplier → own profile → capability → endpoints → required secrets → `ResolvedConnection` |
| `app/connection_manager/http_client.py` | `SupplierHttpClient`: allowed hosts, https, DNS/private-IP block, no redirects, timeouts, idempotent retries, safe logs |
| `app/connection_manager/executor.py` | `execute()` — runs adapter operation, sanitises unexpected failures |
| `app/core/idempotency.py` | In-memory `Idempotency-Key` store for booking/cancel (single instance) |
| `app/services/client_connection_service.py` | Client-safe connection listing / selected connection |
| `app/api/v1/client/connections.py` | `GET /client/connections[/{supplier}]`, `POST /connections/{supplier}/{operation}` |
| `app/db/models/connection_test.py` | `ConnectionTestLog` (sanitized results) |
| `app/services/connection_test_service.py` | Runs adapter `test_connection()` for a profile, logs + audits result |
| `app/api/v1/admin/connection_tests.py` | `POST /admin/profiles/{id}/test`, `GET /{id}/tests` |
| `app/services/dashboard_service.py` | Dashboard counts (clients, suppliers, connections, tokens, failed tests) |
| `app/api/v1/admin/dashboard.py` | `GET /admin/dashboard` |
| `app/cli.py` | Management CLI: `generate-secrets`, `sync-rbac`, `create-admin`, `reencrypt-credentials` |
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
| `alembic/versions/` | Migration scripts (`0001` baseline, `0002` admin identity, `0003` audit logs, `0004` clients, `0005` suppliers, `0006` client api tokens, `0007` connection profiles, `0008` supplier credentials, `0009` endpoint/auth config + profile base_url, `0010` connection test logs) |
| `scripts/mock_supplier.py` | Fake supplier API on 127.0.0.1:9100 (Basic auth, agency-specific data) |
| `scripts/demo_seed.py` | Seeds demo supplier/clients/profiles/credentials/tokens through the admin API |
| `scripts/example_client.py` | Example consuming application using a client token |
| `tests/test_e2e_isolation.py` | Admin-API-configured end-to-end tenant isolation + secret-leak checks |
| `tests/conftest.py` | Migrates a template DB once per session; each test gets a fresh copy; app + client fixtures |
| `tests/helpers.py` | `make_admin()`, `login()`, `make_client()`, `make_token()`, `bearer()`, `make_supplier()`, `make_profile()`, `set_credentials()` |
| `tests/fakes.py` | `FakeHttp`, `connection()`, `AcmeAdapter` test adapter (fixture `acme_adapter`) |
| `tests/` | Pytest suite |

## Frontend (`frontend/`)
| Path | Purpose |
|------|---------|
| `frontend/README.md` | Setup, run and check commands |
| `next.config.ts` | `/api/*` rewrite to FastAPI (`OBLIX_BACKEND_URL`), security headers |
| `src/app/layout.tsx` | Root layout, metadata |
| `src/proxy.ts` | Optimistic redirect to `/login` when no session cookie (backend still enforces) |
| `src/app/login/page.tsx` | Sign-in page |
| `src/app/(dashboard)/layout.tsx` | Dashboard shell wrapped in `AuthProvider` |
| `src/app/(dashboard)/page.tsx` | Overview page |
| `src/app/(dashboard)/clients/` | Client list + `[id]` detail pages |
| `src/app/(dashboard)/suppliers/` | Supplier list + `[id]` detail pages |
| `src/components/` | Shared UI: `Sidebar`, `PageHeader`, `Card`, `StatusPill` (`Status`, `statusTone`) |
| `src/components/ui/` | Primitives: `Button`, `Field`/`TextInput`/`TextArea`/`Select`, `Modal`, `Table`, `Pagination`, feedback banners |
| `src/app/(dashboard)/connections/` | Connection list + `[id]` detail pages |
| `src/features/connections/` | `ConnectionList`, `CreateConnectionModal`, `ConnectionDetail` + cards: settings, credentials (write-only), auth, endpoints, readiness, tests |
| `src/app/(dashboard)/tokens/`, `audit-logs/`, `admins/` | Token management, audit viewer, administrators & roles |
| `src/features/tokens/` | `TokenList` (revoke/rotate), `CreateTokenModal`, `RawTokenModal` (show-once) |
| `src/features/audit/AuditLogList.tsx` | Filterable audit table with expandable sanitized metadata |
| `src/features/admins/AdminList.tsx` | Administrators and role permission matrix |
| `src/features/DashboardOverview.tsx` | Overview stat cards and failed tests |
| `src/features/clients/` | `ClientList`, `CreateClientModal`, `ClientDetail` (edit + status) |
| `src/features/suppliers/` | `SupplierList`, `CreateSupplierModal`, `SupplierDetail` (info, capabilities, allowed hosts) |
| `src/lib/hooks/useApi.ts` | `useApi()` GET hook with reload, `useDebounced()`, `buildQuery()` |
| `src/lib/format.ts` | `formatDateTime()` for UTC timestamps |
| `src/features/SystemStatus.tsx` | Backend health card |
| `src/features/auth/AuthProvider.tsx` | Loads `/admin/auth/me`, `useAuth()` (`admin`, `can()`, `logout()`), redirects on 401 |
| `src/features/auth/LoginForm.tsx` | Login form (safe `next` redirect) |
| `src/features/auth/RequirePermission.tsx` | Permission-gated rendering, `NoAccess` |
| `src/lib/api.ts` | `apiFetch()` (JSON, CSRF header on unsafe methods, 401 event) + `ApiError` |
| `src/lib/navigation.ts` | Sidebar navigation config (`ready`, `permission` per item) |
| `src/types/` | Shared API types (`api.ts`, `auth.ts`, `registry.ts`, `connections.ts`, `governance.ts`) |
