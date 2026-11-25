# Development Workflow

## Tasks
Work follows the task list in `STATUS.md` (T01–T26). One task at a time.

## Per task
1. Implement with type hints and clear module boundaries.
2. Add tests for the feature.
3. Run checks:
   - Backend: `ruff check`, `ruff format --check`, `mypy app`, `pytest`
   - Frontend: `npm run lint`, `npm run typecheck`, `npm run build`
4. Update `INDEX.md` and `STATUS.md`.
5. Review the diff, then commit.

## Commits
- Author: `Oblix Admin <rokon.raz@gmail.com>` (repo-local git config).
- One commit per completed task. Conventional style:
  `feat(scope): ...`, `fix(scope): ...`, `test(scope): ...`, `chore(scope): ...`, `docs: ...`
- Local repository only; no remote push.

## Rules
- Do not claim a feature is complete if it has not been tested.
- No Docker. No secrets in code, fixtures or logs.
- Ask before any major architecture change; record it in `docs/DECISIONS.md`.
