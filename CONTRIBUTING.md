# Contributing to HumanFirst AI

Thanks for helping improve HumanFirst AI. This repository is an MVP, so the most valuable contributions are small, tested changes that preserve the project's human-centric and non-clinical boundaries.

## Ground rules

- Be respectful and constructive.
- Never introduce real worker data, real wearable credentials, or clinical claims.
- Keep simulated data explicitly labelled `is_simulated=True`.
- Keep the risk engine explainable: reason codes, triggered rules, and the non-clinical disclaimer must remain in the response contract.
- Do not commit secrets. `.env` is gitignored; update `.env.example` with placeholders instead.
- Do not claim performance or safety validation that has not been run and documented.

## Development setup

```bash
python -m pip install -e "./backend[dev]"
cd frontend && npm install && cd ..
cp .env.example .env
python scripts/seed_demo_data.py
```

Run the backend and frontend in separate terminals:

```bash
cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
cd frontend && npm run dev
```

Convenience targets also exist: `make setup`, `make dev-backend`, `make dev-frontend`, `make test`, `make smoke`.

## Before you submit

Run all checks that apply to your change:

```bash
# Backend
cd backend && python -m pytest -q --tb=line --disable-warnings

# ML contracts
cd ../ml && python -m pytest -q --tb=line --disable-warnings

# Frontend
cd ../frontend && npm run typecheck
npm test -- --runInBand
npm run build
```

For UI changes, also run browser tests with the backend running:

```bash
cd frontend && npm run test:e2e
```

If your change affects tested source files, run `make coverage` and report the before/after totals. Coverage is informational; new thresholds should be discussed rather than silently introduced.

For API workflow changes:

```bash
python scripts/smoke_api.py
```

Compose configuration can be checked without starting containers:

```bash
$env:AUTH_SECRET_KEY='local-validation-only'; docker compose config --quiet   # PowerShell
AUTH_SECRET_KEY=local-validation-only docker compose config --quiet          # POSIX shell
```

CI runs backend tests, ML tests, frontend unit tests, frontend build, coverage summaries, and security tooling. Ruff and Bandit are currently informational (`continue-on-error: true`); coverage is uploaded as an artifact rather than used as a gate.

## Code organization

### Backend

```text
backend/app/
├── ai/          Feature extraction, model loading, inference, risk, explainability
├── api/         v1 routers plus error handlers and dependencies
├── core/        Config, security, RBAC, audit helpers, exceptions
├── db/          Engine/session setup
├── models/      SQLAlchemy ORM models
├── schemas/     Pydantic request/response schemas
├── services/    Business logic (ingestion, analytics, simulation, scheduling)
├── simulation/  Synthetic signal and worker generation
└── ws/          Authenticated WebSocket connection manager
```

When adding an endpoint:

1. Add or update the ORM model and Pydantic schemas.
2. Put business logic in `app/services/`, not directly in the router.
3. Add the router module under `app/api/v1/`.
4. Import and include it in `backend/app/main.py`.
5. Add permission checks with `require_permission(...)` where appropriate.
6. Add tests under `backend/tests/`.
7. Add a schema migration if the database schema changed.

### Frontend

```text
frontend/src/
├── app/         App Router pages, including the `(app)` dashboard group
├── components/  Shared UI, layout and navigation
├── features/    Feature-scoped providers and components
├── hooks/       React hooks
├── lib/         API client, auth session, WebSocket client, utilities
└── types/       Shared TypeScript contracts
```

When adding a page:

1. Create the page under `frontend/src/app/(app)/...` or `frontend/src/app/login`.
2. Add navigation entries in `frontend/src/components/navigation/nav-config.ts` with the required permission.
3. Use the existing API client and React Query patterns.
4. Add unit tests under `frontend/tests/unit/` and, when user flows matter, e2e tests under `frontend/tests/e2e/`.

### ML

The feature contract is shared between `ml/src/feature_engineering.py` and `backend/app/ai/feature_pipeline.py`. If you change it, update both, retrain, re-export artifacts, and add a contract test. Runtime inference must apply the exported `feature_pipeline.joblib` scaler before calling the classifier.

## Database migrations

```bash
cd backend
python -m alembic upgrade head
python -m alembic revision --autogenerate -m "describe_change"
```

Review generated migrations manually. The local development bootstrap can also create tables from ORM metadata; Alembic remains the versioned schema path.

## Commit and pull request style

Use concise, conventional commit messages:

```text
feat(simulation): add a missing-data scenario
fix(ws): keep connection registration hashable
docs(readme): document the reproducible artifact contract
```

Pull requests should include:

- a short description of what changed and why;
- the commands you ran and their results;
- any new limitations or security considerations;
- tests for bug fixes and new behavior.

## Security reporting

Do not open a public issue for a suspected vulnerability. Redact credentials and report privately to the maintainers. Never paste tokens, passwords, or real worker data into issues, logs, tests, or screenshots.

## License

By contributing, you agree that your contribution is licensed under the repository's MIT license.
