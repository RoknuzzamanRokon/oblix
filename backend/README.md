# OBLIX Backend

FastAPI service. Python 3.12+ (developed on 3.13).

## Setup (Windows PowerShell)
```powershell
cd backend
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env   # then edit values
```

## Setup (Linux / macOS)
```bash
cd backend
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

## Database
MySQL when `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` are set in `.env`
(always over TLS; set `DB_SSL_CA` to verify the server). Without them: SQLite at
`data/oblix.db`. Details: `../docs/DATABASE.md`.
```bash
alembic upgrade head          # create / upgrade the configured database
alembic revision --autogenerate -m "describe change"   # after model changes
alembic check                 # verify models and migrations match
```

## Secrets
```bash
python -m app.cli generate-secrets    # prints OBLIX_TOKEN_PEPPER and OBLIX_ENCRYPTION_KEYS -> paste into .env
```
Without these the API starts in development (tokens / credentials unavailable) but refuses
to start in production. Back up the encryption keys: losing them makes stored supplier
credentials unrecoverable.

## First administrator
```bash
python -m app.cli sync-rbac                       # built-in roles + permissions
python -m app.cli create-admin --email you@example.com --name "Your Name"   # prompts for password
```
Roles: `super_admin`, `admin`, `operator`, `read_only` (see `app/core/permissions.py`).
Passwords: min 12 chars, at least three of lowercase / uppercase / digits / symbols.

## Run
```bash
uvicorn app.main:app --reload --port 8000 --no-access-log
```
- Health: http://127.0.0.1:8000/api/v1/health
- Readiness (DB): http://127.0.0.1:8000/api/v1/health/ready
- API docs (non-production only): http://127.0.0.1:8000/api/docs

## Local end-to-end demo (mock supplier)
Three terminals in `backend/` (venv active):
```bash
python scripts/mock_supplier.py                         # fake supplier on 127.0.0.1:9100
uvicorn app.main:app --reload --port 8000 --no-access-log
python scripts/demo_seed.py --email you@example.com      # creates MOCK, XCLIENT, YCLIENT, tokens
```
Then call OBLIX like a consuming app:
```bash
# PowerShell: $env:OBLIX_TOKEN="oblix_sandbox_..."; python scripts/example_client.py
OBLIX_TOKEN=oblix_sandbox_... python scripts/example_client.py
```
XCLIENT gets agency `XA` data, YCLIENT gets `YA` — same adapter, different credentials.
The `mock` adapter is registered only when `OBLIX_ENVIRONMENT` is not `production`.

## Checks
```bash
ruff check . && ruff format --check . && mypy app && pytest
```
