# Architecture

## Style

HumanFirst AI is a **modular monolith**: one FastAPI process owns ingestion, AI inference, simulation, persistence, WebSockets, and business rules. The Next.js frontend is a separate process and reaches the backend through relative `/api/v1/*` paths. This keeps a local demo simple while preserving clear internal boundaries.

See [`diagrams/overview.mmd`](diagrams/overview.mmd), [`diagrams/data-flow.mmd`](diagrams/data-flow.mmd), and [`diagrams/simulation-sequence.mmd`](diagrams/simulation-sequence.mmd).

```mermaid
flowchart LR
  UI[Next.js dashboard] -->|relative /api/v1| API[FastAPI]
  UI -->|WS /api/v1/ws?token| WS[ConnectionManager]
  SIM[Synthetic simulator] -->|10 PAMAP2 channels| API
  API --> DB[(SQLite / PostgreSQL)]
  API --> ML[Activity model + scaler]
  ML --> RISK[Heuristic risk engine]
  RISK --> ALERTS[Alerts + recommendations]
  ALERTS --> WS
  ALERTS --> DB
  DB --> UI
```

## Backend layers

| Layer | Location | Responsibility |
|---|---|---|
| Routers | `backend/app/api/v1/` | HTTP/WS contract, auth dependencies, serialization |
| Services | `backend/app/services/` | Ingestion, analytics, scheduling, simulation lifecycle |
| AI | `backend/app/ai/` | 73-feature extraction, model load/inference, risk, SHAP explanations |
| Simulation | `backend/app/simulation/` | Synthetic workers, deterministic signal generation, scenarios |
| Models | `backend/app/models/` | SQLAlchemy ORM entities |
| Schemas | `backend/app/schemas/` | Pydantic request/response validation |
| Core | `backend/app/core/` | Config, security, RBAC, audit, exceptions |
| WebSocket | `backend/app/ws/manager.py` | Authenticated organization-scoped fan-out |

Routers stay thin. Business logic lives in services so it can be exercised by API tests and the smoke script through the same code path used by the UI.

## Data domains

- **Identity:** organization, department, user, role.
- **Workforce:** worker profile, device, breaks, task definitions/assignments.
- **Telemetry:** sensor readings for the 10 PAMAP2-compatible channels; activity segments.
- **AI output:** assessments with predicted activity, confidence, risk score/level, reason codes, and explanation payloads.
- **Decision support:** alerts, recommendations, human approval/rejection records.
- **Operations:** simulation sessions, audit logs, settings, integrations.
- **Observability:** liveness/readiness and request logs; no secret values are logged.

ORM types use portable SQLAlchemy `JSON` and `Uuid`, so the same models run on local SQLite and Compose PostgreSQL. Local SQLite uses WAL mode and a 30-second busy timeout for simulation/API concurrency.

## Request flow

1. Browser calls a relative `/api/v1` path.
2. Next.js rewrites it to `BACKEND_ORIGIN` (localhost in dev, `http://backend:8000` in Compose).
3. FastAPI validates the bearer token, active user, and required permission.
4. Router delegates to a service, which opens an async DB session.
5. For ingestion/simulation, readings pass through validation, feature extraction, model inference, risk evaluation, alert/recommendation creation, and persistence.
6. Relevant events are broadcast to authorized WebSocket clients and remain queryable from the database.

## AI and inference contract

Training and runtime share the same 73-feature contract:

- 10 channels × 7 statistics = 70 features;
- 3 acceleration correlations;
- `window_size=200`, `stride=100`, 100 Hz, `min_valid_pct=0.80`;
- channel order and feature-name order are explicit and tested.

`ModelLoader` eagerly loads at startup:

- `activity_model.joblib` — plain `RandomForestClassifier`;
- `label_encoder.joblib` — maps class indices to PAMAP2 activity IDs;
- `feature_names.json` — expected feature order;
- `feature_pipeline.joblib` — fitted `StandardScaler`.

Inference and SHAP explanations both use the **scaled** matrix. This matters: training fits the scaler on the train split, and skipping it changes predictions. Model failure is non-fatal; the fallback is labelled low-confidence heuristic output.

Feature extraction normalizes naive and timezone-aware timestamps before pivoting, preventing mixed-offset failures.

## Risk and human-in-the-loop

`risk_engine.py` implements `heuristic-v1`. It combines elevated heart rate, movement energy, sustained activity, data quality, and break context into a score and reason codes. Every assessment carries:

```text
Operational workload and ergonomic strain indicator only —
not a clinical assessment or medical diagnosis.
```

Recommendations are proposals. Approval/rejection is an explicit endpoint action; the request body cannot silently approve. Successful decisions are committed and written to the audit log.

## Simulation lifecycle

- `SimulationManager` enforces one active session per organization.
- Worker/device UUIDs are derived from seed **and session ID**, so reusing a seed cannot collide with stale workers.
- Each tick generates readings through the real ingestion path, publishes events, and commits.
- An in-memory deque keeps the live tail. Completed or restarted sessions reconstruct event shape from persisted assessments.
- Stop/reset cancel and **await** the background task before the control-plane transaction commits. This avoids SQLite writer locking.
- Reset deletes session-scoped sensor readings, assessments, and generated workers/devices/assignments/alerts/recommendations/breaks.

## WebSocket contract

`GET /api/v1/ws?token=<access JWT>` authenticates by query token, verifies role/organization claims, accepts the socket, and registers an identity-hashable `Connection` in a set. Fan-out is organization-scoped, permission-aware, and uses bounded per-connection queues; slow consumers are dropped rather than blocking the backend. The database remains the source of truth.

## Frontend state and security

- Access tokens are held in memory in `frontend/src/lib/auth.ts`; no `localStorage`/`sessionStorage` persistence.
- Login passes the newly issued token explicitly to `/auth/me` bootstrap.
- Navigation and API actions are gated by permissions both in the UI and on the server.
- The API client parses structured backend errors and redirects unauthenticated users to login.

## Persistence and migrations

Local development uses `sqlite+aiosqlite:///./data/humanfirst.db`; Compose uses PostgreSQL. Alembic has one initial migration under `backend/alembic/versions/`, and upgrade/downgrade were verified on a fresh SQLite database. Startup bootstrap also creates missing tables and seeds demo identities.

## Deployment posture

This architecture is suitable for a local demo and further development. A production deployment would need HTTPS, an HttpOnly refresh-cookie flow, managed secrets, PostgreSQL tuning, model artifact versioning, rate limiting beyond the current login limiter, monitoring, and independent validation before any worker-facing use.
