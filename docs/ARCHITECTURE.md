# Architecture

## Purpose
OBLIX is the single trusted connection layer between internal applications and external
suppliers. A supplier owns its integration definition (adapter code). A Client-Supplier
Connection Profile owns the client-specific credentials and configuration.

## Two authentication boundaries
1. **Client → OBLIX**: consuming app sends `Authorization: Bearer oblix_<env>_<prefix>_<secret>`.
   The token identifies exactly one client, one environment and a set of scopes.
2. **OBLIX → Supplier**: OBLIX resolves the client's profile, decrypts the needed credentials
   in memory only, and lets the supplier adapter authenticate and call the supplier API.

## Request flow (client API)
```
token → client → scope check → supplier → profile(client, supplier, env)
      → capability check → endpoints → required credentials → decrypt (memory)
      → adapter auth strategy → HTTPX call (allowed hosts only) → sanitize → response
```

## Backend layers
| Layer | Folder | Rule |
|-------|--------|------|
| Routes | `app/api/v1/{admin,client}` | Thin. Parse, call service, return schema. |
| Schemas | `app/schemas` | Pydantic request/response models. Never contain secrets in responses. |
| Services | `app/services` | Business logic, transactions, audit calls. |
| Repositories | `app/repositories` | All SQLAlchemy queries. No raw SQL. |
| Models | `app/db/models` | SQLAlchemy 2 typed models, portable types only. |
| Connection manager | `app/connection_manager` | Resolver, credential loader, endpoint loader, executor. |
| Supplier adapters | `app/supplier_adapters` | One reusable adapter per supplier; receives a resolved connection. |
| Core | `app/core` | Config, security, encryption, logging, errors. |

## Main modules
Identity & Access, Clients, Supplier Registry, Connection Profiles, Credential Vault,
Endpoint & Auth Config, Adapter Engine, Client Connection APIs, Connection Testing,
Audit Logs, Health.

## Frontend
Next.js (App Router) admin dashboard. All API calls go through a Next.js rewrite
(`/api/*` → FastAPI) so the admin session cookie is same-origin. The frontend never
receives secret values.

## Database
SQLite during development (`backend/data/oblix.db`), MySQL later. SQLAlchemy 2 + Alembic
from the first migration; portable column types; UTC timestamps; foreign keys enforced.
