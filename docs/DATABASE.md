# Database

SQLite in development (`backend/data/oblix.db`), MySQL later. All schema changes go
through Alembic (`backend/alembic/versions`, revisions `0001`–`0011`).

## Tables
| Table | Purpose | Key constraints |
|---|---|---|
| `admin_users` | Dashboard administrators (Argon2id hash, lockout fields) | unique email |
| `roles`, `permissions`, `admin_user_roles`, `role_permissions` | RBAC (synced from code) | unique names/codes and pairs |
| `admin_sessions` | Server-side sessions (SHA-256 of session id + CSRF token) | unique session_hash |
| `audit_logs` | Append-only audit trail, sanitized metadata | actor FK RESTRICT; client_id without FK |
| `clients` | Tenants | unique client_code |
| `client_api_tokens` | HMAC-SHA256 token hashes, env, scopes, expiry, revocation, rotation link | unique token_hash |
| `suppliers` | Supplier master data | unique supplier_code, slug |
| `supplier_capabilities` | Supported operations | unique (supplier_id, capability_code) |
| `supplier_allowed_hosts` | SSRF allowlist | unique (supplier_id, host) |
| `supplier_api_profiles` | Client-supplier connection per environment, base_url, timeouts | unique (client_id, profile_code); unique nullable `default_key` |
| `supplier_credentials` | AES-256-GCM ciphertext + key version | unique (profile_id, credential_key) |
| `supplier_endpoint_configs` | Per-operation overrides | unique (profile_id, endpoint_key) |
| `supplier_auth_configs` | Auth type + non-secret config + token endpoint | unique profile_id |
| `connection_test_logs` | Sanitized test results | index (profile_id, tested_at) |
| `client_request_logs` | One row per client API call: endpoint, operation, token, status, HTTP/error code, latency (no payloads) | index (client_id, id), index created_at; token/profile FK SET NULL |

## Portability rules
- SQLAlchemy 2 typed models, portable types (`BigInteger` → `INTEGER` on SQLite for rowid).
- Deterministic constraint names (naming convention) for both databases.
- Datetimes stored as naive UTC, exposed as aware UTC (`UTCDateTime`).
- No partial indexes; the single-default rule uses a nullable unique `default_key`.
- SQLite connections enable `foreign_keys`, WAL and a busy timeout.
- `tests/test_database.py::test_models_match_migrations` fails if a model changes without
  a migration.

## MySQL migration checklist (Phase 12)
1. `pip install PyMySQL` and create the database with `utf8mb4`.
2. Generate DDL for review: `DATABASE_URL=mysql+pymysql://... alembic upgrade head --sql`
   (verified to render all 19 tables without errors).
3. Run `alembic upgrade head` against an empty MySQL schema and run the test suite against it.
4. Export SQLite data and import in dependency order (clients/suppliers → profiles →
   credentials/endpoints/auth → tokens → audit → request logs, or skip request logs). Ciphertext moves unchanged; keep the same
   encryption keys and token pepper.
5. Rehearse on a copy, verify connection tests and client calls, then switch `DATABASE_URL`.
Changing the URL alone is not a migration.
