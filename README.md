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
| Database | SQLite now, MySQL later                | `backend/data/` |

No Docker. Both apps run as native local processes.

## Documentation

- [INDEX.md](INDEX.md) — module and file map
- [STATUS.md](STATUS.md) — task progress
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/DECISIONS.md](docs/DECISIONS.md) — architecture decision records
- [docs/SECURITY.md](docs/SECURITY.md)
- [docs/DEVELOPMENT_WORKFLOW.md](docs/DEVELOPMENT_WORKFLOW.md)

Local setup instructions are added as the backend and frontend are created.
