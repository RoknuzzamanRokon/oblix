# OBLIX API Reference (v1)

Base path: `/api/v1`. Interactive docs (non-production): `/api/docs`.

## Conventions
- Errors: `{"success": false, "error": {"code", "message", "details?"}, "request_id"}`.
  Every response carries an `x-request-id` header.
- Lists: `{"items": [...], "total", "page", "page_size"}` with `?page=&page_size=` (max 100).
- Timestamps: ISO-8601 UTC.

## Health
| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/health/ready` | Database check (503 when unavailable) |

## Admin API (dashboard) — session cookie + `X-CSRF-Token` on POST/PUT/PATCH/DELETE
| Method | Path | Permission |
|---|---|---|
| POST | `/admin/auth/login` | — (rate limited, lockout) |
| POST | `/admin/auth/logout` | session |
| GET | `/admin/auth/me` | session |
| GET | `/admin/dashboard` | dashboard.read |
| GET | `/admin/admins`, `/admin/roles` | admins.read |
| GET/POST | `/admin/clients` | clients.read / clients.write |
| GET/PATCH | `/admin/clients/{id}` | clients.read / clients.write |
| GET | `/admin/clients/{id}/traffic` | clients.read |
| GET/POST | `/admin/suppliers` | suppliers.read / suppliers.write |
| GET/PATCH | `/admin/suppliers/{id}` | suppliers.read / suppliers.write |
| PUT | `/admin/suppliers/{id}/capabilities` | suppliers.write |
| PUT | `/admin/suppliers/{id}/allowed-hosts` | suppliers.write |
| GET | `/admin/adapters` | suppliers.read |
| GET/POST | `/admin/profiles` | profiles.read / profiles.write |
| GET/PATCH | `/admin/profiles/{id}` | profiles.read / profiles.write |
| POST | `/admin/profiles/{id}/set-default` | profiles.write |
| GET/PUT | `/admin/profiles/{id}/credentials` | credentials.read / credentials.write |
| GET/PUT | `/admin/profiles/{id}/endpoints` | profiles.read / profiles.write |
| GET/PUT | `/admin/profiles/{id}/auth` | profiles.read / profiles.write |
| GET | `/admin/profiles/{id}/readiness` | profiles.read |
| POST | `/admin/profiles/{id}/test` | connections.test |
| GET | `/admin/profiles/{id}/tests` | profiles.read |
| GET | `/admin/tokens` | tokens.read |
| GET/POST | `/admin/clients/{id}/tokens` | tokens.read / tokens.write |
| POST | `/admin/tokens/{id}/revoke`, `/admin/tokens/{id}/rotate` | tokens.write |
| GET | `/admin/audit-logs` | audit.read |

List extras: `GET /admin/clients` rows carry `usage` (connections, production connections,
active tokens, last API use); `GET /admin/suppliers` rows carry `adapter_installed`,
`adapter_name`, `supported_operations`, `host_count`, `connection_count`, `client_count`;
`GET /admin/profiles` rows carry `readiness` and `last_test`; `GET /admin/tokens` accepts
`status=active|expired|revoked` and `search`.

`GET /admin/clients/{id}/traffic?after_id=&window_minutes=60&limit=50&environment=` returns
the client's API calls newer than `after_id` (newest first) plus aggregates for the window:
calls per minute, success rate, p50/p95 latency, per endpoint, per app (token) and problems.
`blocked_at_oblix` marks calls OBLIX refused before contacting the supplier. Rows hold call
facts only, never request or response bodies, headers, tokens or credentials. The dashboard
polls it every 2.5 s. Old rows are removed with `python -m app.cli prune-request-logs --days 30`.

Credential values are write-only. `GET .../credentials` returns key names, types, key
version and a masked value only. Token creation/rotation returns `raw_token` exactly once.

## Client API — `Authorization: Bearer oblix_<env>_<prefix>_<secret>`
| Method | Path | Scope |
|---|---|---|
| GET | `/client/me` | any valid token |
| GET | `/client/connections` | `connections:read` |
| GET | `/client/connections/{supplier}` | `connections:read` |
| POST | `/connections/{supplier}/{operation}` | `ops:<operation>` |

`operation` ∈ `search`, `availability`, `booking`, `cancel`, `content`. The JSON body is
passed to the supplier adapter. The client and environment come only from the token.
`booking` / `cancel` accept an `Idempotency-Key` header (replayed for 24 h).

Success envelope:
```json
{
  "success": true,
  "supplier": "mock",
  "operation": "availability",
  "environment": "sandbox",
  "profile_code": "XCLIENT-MOCK-SANDBOX",
  "data": { "...": "supplier response" },
  "meta": { "request_id": "…", "latency_ms": 42, "attempts": 1, "supplier_status": 200, "idempotent_replay": false }
}
```

### Python example
```python
import httpx

headers = {"Authorization": "Bearer oblix_sandbox_..."}
r = httpx.post(
    "http://127.0.0.1:8000/api/v1/connections/mock/availability",
    json={"country_code": "JP", "from": "2026-12-01", "to": "2026-12-05", "hotel_id": ["JP10010549"]},
    headers=headers,
    timeout=60,
)
r.raise_for_status()
print(r.json()["data"])
```

## Error codes
| Code | HTTP | Meaning |
|---|---|---|
| INVALID_CLIENT_TOKEN | 401 | Token missing, malformed or unknown |
| TOKEN_EXPIRED / TOKEN_REVOKED | 401 | Token no longer valid |
| CLIENT_DISABLED | 403 | Client suspended or disabled |
| INSUFFICIENT_SCOPE | 403 | Token lacks the scope |
| SUPPLIER_NOT_FOUND | 404 | No supplier with that slug |
| SUPPLIER_DISABLED | 403 | Supplier disabled |
| SUPPLIER_CONNECTION_NOT_CONFIGURED | 404 | Client has no profile for this supplier/environment |
| SUPPLIER_CONNECTION_DISABLED | 403 | Profiles exist but none active |
| OPERATION_NOT_SUPPORTED | 400 | Adapter or supplier capability does not allow it |
| CREDENTIAL_CONFIGURATION_ERROR | 500 | Required credential missing/expired/undecryptable |
| ENDPOINT_CONFIGURATION_ERROR | 500 | Base URL / endpoint missing or not allowed |
| SUPPLIER_AUTH_FAILED | 502 | Supplier rejected OBLIX credentials |
| SUPPLIER_TIMEOUT | 504 | Supplier did not answer in time |
| SUPPLIER_API_ERROR | 502 | Supplier error (supplier status in `details`) |
| VALIDATION_ERROR, NOT_FOUND, CONFLICT, RATE_LIMITED, NOT_AUTHENTICATED, PERMISSION_DENIED, CSRF_FAILED, INTERNAL_ERROR | — | Generic |
