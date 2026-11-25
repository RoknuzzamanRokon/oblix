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

## Secret handling in code
- Decryption only inside the credential service / loader.
- Plaintext lives in memory only for the duration of one supplier call.
- Resolved connection objects implement a redacted `__repr__`.

## Key rotation (planned)
Add new key version → set it active → run re-encrypt script → remove old key once no
rows reference it.
