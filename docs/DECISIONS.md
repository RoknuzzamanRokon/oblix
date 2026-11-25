# Architecture Decision Records

Each decision: context → decision → consequence. Changes to these require owner approval.

## ADR-001 Standalone service, no Docker
Native Python and Node processes. Linux deployment later (systemd); local testing first.

## ADR-002 SQLite first, MySQL-ready
SQLAlchemy 2 typed models + Alembic (`render_as_batch=True` for SQLite ALTERs).
`PRAGMA foreign_keys=ON` on every SQLite connection. UTC stored via a TypeDecorator.
No partial indexes or DB-specific SQL.

## ADR-003 Client tokens: opaque + HMAC-SHA256
Format `oblix_<env>_<prefix>_<secret>` with a 256-bit random secret. Stored as
HMAC-SHA256(pepper, token); pepper lives in env, not DB. Deterministic hash allows indexed
lookup; constant-time compare. Raw token shown once.

## ADR-004 Token bound to environment
Each client token is bound to `sandbox` or `production`. The resolver uses the token's
environment; the request body cannot pick it. A sandbox token can never reach production
credentials.

## ADR-005 AES-256-GCM with AAD and key versions
Keyring in env: `OBLIX_ENCRYPTION_KEYS` (version → base64 32-byte key) and
`OBLIX_ACTIVE_KEY_VERSION`. Random 96-bit nonce per encryption. AAD =
`profile:<profile_id>|key:<credential_key>` so ciphertext copied to another profile fails.
Blob: `v1:<key_version>:<base64(nonce)>:<base64(ciphertext+tag)>`.

## ADR-006 Portable single-default profile
`supplier_api_profiles.default_key` is nullable + unique. Set to
`<client_id>:<supplier_id>:<environment>` when the profile is the default, NULL otherwise.
Works on SQLite and MySQL (multiple NULLs allowed).

## ADR-007 Adapter owns its contract
Each adapter declares in code: auth type, required credential keys, supported operations,
default endpoint paths. The database stores values only. Profile configuration is validated
against the adapter contract.

## ADR-008 SSRF protection by supplier host allowlist
`supplier_allowed_hosts` per supplier. Base URLs must be HTTPS (HTTP only allowed for
localhost in dev), match an allowed host, and not resolve to private/link-local addresses.
Checked when saved and again before each request.

## ADR-009 Server-side admin sessions
`admin_sessions` table stores a hash of the session id. Cookie is HttpOnly, SameSite=Lax,
Secure in production. CSRF: double-submit token header on state-changing requests.

## ADR-010 Retries only for idempotent operations
availability/search/content may retry on network errors/5xx. Booking and cancel never
auto-retry. Booking accepts an `Idempotency-Key` header.

## ADR-011 No secret reveal in MVP
Credentials are write-only through the API. A reveal flow, if ever needed, will be a
separate permission-gated, audited feature.

## ADR-012 First real supplier: TBO
TBO is the first real supplier adapter. A mock supplier adapter is built first so the
full pipeline and tenant isolation are tested without external dependencies.

## ADR-013 Git
Local repository only (no remote push). Author identity `Oblix Admin`. One commit per
completed task, after tests and lint pass.

## ADR-014 Response shapes
Errors always use the envelope `{"success": false, "error": {code, message, details?}, "request_id"}`.
Successful responses return the resource directly. List endpoints return
`{"items": [...], "total": n, "page": p, "page_size": s}`.

## ADR-015 Audit log integrity
`audit_logs` is append-only. `actor_admin_id` references `admin_users` with `ON DELETE
RESTRICT` (admins are disabled, never deleted). `client_id` is stored without a foreign key so
audit history is never blocked or removed by client changes. Audit rows are written in the
same transaction as the change they describe.

## ADR-016 Profile selection
For a client request the resolver loads only the authenticated client's profiles for the
supplier and the token's environment. It uses the default profile if it is `active`,
otherwise the `active` profile with the lowest priority number. `testing` profiles are
only used by admin connection tests. No profile → `SUPPLIER_CONNECTION_NOT_CONFIGURED`;
profiles exist but none usable → `SUPPLIER_CONNECTION_DISABLED`.

## ADR-017 Endpoint resolution
A profile has one `base_url`. Each adapter operation has a default path in code. A row in
`supplier_endpoint_configs` overrides base URL, path, method, content type or adds
non-secret `extra_config` for one operation. Effective URL = base + path, validated
against the supplier's allowed hosts on save and again on every request. The runtime
OAuth2 access token is cached in memory only (no `token_expires_at` column).
