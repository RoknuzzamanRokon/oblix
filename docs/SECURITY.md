# Security Rules

## Never
- Never commit `.env`, keys, real credentials, or database files.
- Never log or return: supplier passwords, API keys, client secrets, access tokens,
  OBLIX client tokens, Authorization headers, session ids, encryption keys.
- Never accept a `client_id` from a request body to choose credentials.
- Never return decrypted supplier credentials to consuming applications.
- Never let an API caller supply an arbitrary target URL.

## Controls
| Control | Implementation |
|---------|----------------|
| Supplier secrets at rest | AES-256-GCM, unique nonce, AAD bound to profile + key, key version stored |
| Keys | Outside DB and Git (env / secret file); KMS/Vault later |
| Client tokens | HMAC-SHA256 hash only; raw shown once; expiry, revoke, rotate |
| Admin passwords | Argon2id |
| Admin sessions | Server-side, hashed id, HttpOnly/SameSite/Secure cookie, CSRF token |
| Rate limiting | Login and sensitive endpoints |
| Authorization | RBAC for admins; client + scope + environment for machine tokens |
| Logging | Redaction filter on all log records; sanitized supplier errors |
| SSRF | Supplier host allowlist, HTTPS, private IP block |
| Audit | Credential changes, token create/revoke/rotate, profile/status changes, logins |

## Admin login
- Same error for unknown email, wrong password, disabled or locked account.
- 5 consecutive failures lock the account for 15 minutes.
- 20 login attempts per IP per 5 minutes (in-memory; move to Redis for multi-instance).
- Session cookie `oblix_session`: HttpOnly, SameSite=Lax, Secure in production.
- CSRF cookie `oblix_csrf` (readable by JS) must be echoed in `X-CSRF-Token` on
  POST/PUT/PATCH/DELETE; compared against a hash stored in the session row.
- Sessions expire after 12 h absolute or 60 min idle; disabling an admin revokes access
  on the next request.

## Secret handling in code
- Decryption only inside the credential service / loader.
- Plaintext lives in memory only for the duration of one supplier call.
- Resolved connection objects implement a redacted `__repr__`.

## Key rotation
1. Generate a key: `python -m app.cli generate-secrets` (use only the key line).
2. Append it to `OBLIX_ENCRYPTION_KEYS` as `v2:...` and set `OBLIX_ACTIVE_KEY_VERSION=v2`.
3. Restart, then `python -m app.cli reencrypt-credentials --dry-run`, then without `--dry-run`.
4. Remove the old key only after the command reports 0 rows left on it.
