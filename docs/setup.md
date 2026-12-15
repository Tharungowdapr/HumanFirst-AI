# Setup guide

## Prerequisites

| Tool | Verified use | Notes |
|---|---|---|
| Python | 3.12 in this workspace | Project requires 3.11+ |
| Node.js | used by Next.js 15 | 18+ recommended by the frontend toolchain |
| npm | used for frontend install/test/build | `package-lock.json` is committed |
| Docker Compose | v5.5.1 used for config validation | Full container startup was not exercised here |
| Git | any recent version | Repository root in this workspace is unusual; use project-scoped status commands |

## Local development (zero database setup)

From the repository root:

```bash
python -m pip install -e "./backend[dev]"
cd frontend && npm install && cd ..
cp .env.example .env
```

Generate and set a real local secret in `.env`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Replace `AUTH_SECRET_KEY` with the generated value. Keep `DATABASE_URL` as the SQLite default unless you deliberately want another database:

```text
DATABASE_URL=sqlite+aiosqlite:///./data/humanfirst.db
```

Seed demo accounts and the demo organization:

```bash
python scripts/seed_demo_data.py
```

Start the two services in separate terminals:

```bash
# Terminal 1
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2
cd frontend
npm run dev
```

Useful URLs:

- UI: <http://localhost:3000>
- Swagger UI: <http://127.0.0.1:8000/docs>
- OpenAPI JSON: <http://127.0.0.1:8000/openapi.json>
- Liveness: <http://127.0.0.1:8000/health/live>
- Readiness: <http://127.0.0.1:8000/health/ready>

Note that bare `/health` intentionally returns 404; use `/health/live` or `/health/ready`.

If port `8000` is already used by another local service, start the backend with `--port 8001` and start the frontend with:

```bash
BACKEND_ORIGIN=http://127.0.0.1:8001 NEXT_PUBLIC_WS_URL=ws://127.0.0.1:8001 npm run dev
```

Playwright reads `BACKEND_ORIGIN`; set `NEXT_PUBLIC_WS_URL` in the same shell when running browser tests so the live channel uses the same port. This workspace used that override because another project held port `8000`.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Admin | `admin@humanfirst.example.com` | `DemoAdmin!2026` |
| Supervisor | `supervisor@humanfirst.example.com` | `DemoSupervisor!2026` |
| Operator | `operator@humanfirst.example.com` | `DemoOperator!2026` |

These are seeded idempotently on first backend startup as well as by the seed script. They are public demo credentials only.

## Model artifacts

`ml/artifacts/*.joblib` and `ml/data/processed/*` are gitignored. In this workspace they were generated from the real public PAMAP2 dataset. On a fresh clone you must run the ML pipeline before the API can preload the classifier:

```bash
cd ml
python src/download_data.py --output-dir data/raw
python src/validate_data.py --data-dir data/raw --report-dir reports
python src/preprocess.py --data-dir data/raw --output-dir data/processed
python src/feature_engineering.py --input-file data/processed/pamap2_combined.parquet --output-dir data/processed
python src/train.py --config configs/activity_baseline.yaml
python src/evaluate.py --config configs/evaluation.yaml
python src/explain.py
python src/export_model.py
```

`download_data.py` downloads the UCI PAMAP2 archive and verifies SHA-256 `76b3580bd5a804121f507717cb498c66a312ef5c774f4a78ac470e6558add352`. The UCI archive contains a nested `PAMAP2_Dataset.zip` that must be extracted; the provided script handles that layout.

Expected readiness with artifacts present:

```json
{
  "status": "ready",
  "database": "healthy",
  "model_loaded": true,
  "model_version": "pamap2-rf-v1.0.0"
}
```

Without artifacts, startup is non-fatal: readiness reports `model_loaded=false` and inference uses an explicitly labelled low-confidence heuristic fallback.

## Docker Compose

```bash
cp .env.example .env
# Set AUTH_SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```

Compose services:

| Service | Purpose |
|---|---|
| `postgres` | PostgreSQL database with healthcheck |
| `redis` | Redis service; not required by the MVP logic |
| `backend` | FastAPI on port 8000 with model/data mounts |
| `frontend` | Next.js standalone server on port 3000 |

The backend image contains application code but not the Alembic directory; local schema bootstrap runs from ORM metadata. The frontend receives `BACKEND_ORIGIN=http://backend:8000` and rewrites browser-relative `/api/v1/*` requests server-side.

Validate configuration without starting containers:

```bash
# PowerShell
$env:AUTH_SECRET_KEY='local-config-validation-only-not-a-real-secret'
docker compose config --quiet

# POSIX shell
AUTH_SECRET_KEY=local-config-validation-only-not-a-real-secret docker compose config --quiet
```

## Verification commands

```bash
cd backend && python -m pytest -q --tb=line --disable-warnings
cd ../ml && python -m pytest -q --tb=line --disable-warnings
cd ../frontend && npm run typecheck
npm test -- --runInBand
npm run build
npm run test:e2e       # requires backend on 127.0.0.1:8000
cd .. && python scripts/smoke_api.py
```

To reproduce measured coverage instead of plain test output:

```bash
make coverage
```

This runs `pytest-cov` for backend and ML and Jest coverage for frontend. CI uploads the same summaries; exact verified totals and caveats are in `docs/verification-metrics.md`.

## Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `/health` returns 404 | Correct behavior | Use `/health/live` or `/health/ready` |
| `model_loaded=false` | Artifacts missing or `MODEL_PATH` wrong | Run ML pipeline; check path relative to `backend/` |
| Playwright cannot reach API | Backend not running on 8000 | Start backend first; e2e config sets `BACKEND_ORIGIN=http://127.0.0.1:8000` |
| WebSocket closes immediately | Missing/expired token | Use a fresh access JWT: `/api/v1/ws?token=<access JWT>` |
| Login works but `/auth/me` fails | Token not passed in bootstrap request | Frontend uses explicit token bootstrap; keep API client changes consistent |
| SQLite `database is locked` | Control-plane transaction open during writer commit | Simulation stop/reset now cancels and drains the writer before opening its transaction |
| Git status shows `C:\` entries | Repository root is the drive root | Use `git status --short -- .` from the project directory |
