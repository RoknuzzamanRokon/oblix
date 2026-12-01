# OBLIX — The Hidden Core

Centralized Supplier Connection & Authentication Platform.

OBLIX stores client-specific supplier credentials and configuration in one place and
executes supplier API calls on behalf of consuming applications (Mapping Panel, Rate
Update Engine, Booking System, internal scripts). Consuming apps authenticate with an
OBLIX client token; they never see supplier passwords.

| Part     | Tech                                   | Folder      |
|----------|----------------------------------------|-------------|
| Backend  | Python 3.13, FastAPI, SQLAlchemy 2, Alembic | `backend/`  |
| Frontend | Next.js, TypeScript, Tailwind CSS      | `frontend/` |
| Database | MySQL (`DB_*` in `.env`), SQLite fallback | `docs/DATABASE.md` |

No Docker. Both apps run as native local processes.

## Quick start (local)

Requirements: Python 3.12+ (3.13 recommended), Node.js 20+.

### 1. Backend
```powershell
cd backend
py -3.13 -m venv .venv; .venv\Scripts\Activate.ps1        # Linux: python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
Copy-Item .env.example .env                                # Linux: cp .env.example .env
python -m app.cli generate-secrets                         # paste the printed lines into .env
alembic upgrade head
python -m app.cli create-admin --email you@example.com --name "Your Name"
uvicorn app.main:app --reload --port 8000 --no-access-log
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev            # http://localhost:3000
```

### 3. Try it end to end (optional)
```bash
cd backend
python scripts/mock_supplier.py                      # fake supplier on :9100
python scripts/demo_seed.py --email you@example.com   # demo clients, profiles, tokens
OBLIX_TOKEN=oblix_sandbox_... python scripts/example_client.py
```

### Checks
```bash
cd backend  && ruff check . && ruff format --check . && mypy app && pytest
cd frontend && npm run lint && npm run typecheck && npm run build
```

## Documentation

- [INDEX.md](INDEX.md) — module and file map
- [STATUS.md](STATUS.md) — task progress and MVP checklist
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/API.md](docs/API.md)
- [docs/DATABASE.md](docs/DATABASE.md)
- [docs/SECURITY.md](docs/SECURITY.md)
- [docs/DECISIONS.md](docs/DECISIONS.md) — architecture decision records
- [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md)
- [postman/Oblix.postman_collection.json](postman/Oblix.postman_collection.json) — Postman
  collection of the client API (every supplier's availability and content), built from the
  "Calling OBLIX" section of each adapter README. Import it, then set the `oblixToken` variable.
