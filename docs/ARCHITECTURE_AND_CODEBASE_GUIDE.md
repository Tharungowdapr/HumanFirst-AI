# HumanFirst AI — Architecture, Data Flow & Codebase Guide

This document provides a complete technical reference of the **HumanFirst AI** system architecture, end-to-end data flow, and repository file structure with key modules and functions.

---

## 1. System Architecture

HumanFirst AI is structured as a **Modular Monolith** with clear separation between presentation, API routing, business services, AI inference, simulation, and persistence.

```text
+-----------------------------------------------------------------------+
|                        VERCEL (Next.js 15)                            |
|  App Router Pages | TanStack Query | Recharts | WebSocket Client      |
+-----------------------------------+-----------------------------------+
                                    | HTTPS (/api/v1/*) & WSS (/ws)
                                    ▼
+-----------------------------------------------------------------------+
|                        RENDER (FastAPI Backend)                       |
|  +------------------+  +-------------------+  +--------------------+  |
|  | API v1 Routers   |  | Auth & RBAC       |  | WebSocket Manager  |  |
|  | (auth, workers,  |  | (JWT, Argon2/     |  | (org-scoped        |  |
|  |  sensors, sim,   |  |  Bcrypt, IDOR     |  |  broadcasts)       |  |
|  |  alerts, sched)  |  |  guards)          |  |                    |  |
|  +--------+---------+  +-------------------+  +---------+----------+  |
|           |                                             ▲             |
|           ▼                                             |             |
|  +------------------------------------------------------+----------+  |
|  |                     Service Layer                               |  |
|  |  worker_service | sensor_service | alert_service |              |  |
|  |  analytics_service | recommendation_service | simulation_service|  |
|  +--------+---------------------------------------------+----------+  |
|           |                                             |             |
|           ▼                                             ▼             |
|  +----------------------------------+  +---------------------------+  |
|  | AI & Risk Pipeline               |  | Simulation Engine         |  |
|  |  feature_pipeline.py             |  |  engine.py (asyncio loop) |  |
|  |  model_loader.py (Joblib RF)     |  |  worker_generator.py      |  |
|  |  inference_service.py            |  |  sensor_generator.py      |  |
|  |  risk_engine.py (heuristics)     |  |  scenarios.py             |  |
|  |  explainability.py (SHAP/rules)  |  |  clock.py                 |  |
|  +----------------+-----------------+  +---------------------------+  |
+-------------------|---------------------------------------------------+
                    | SQLAlchemy 2.0 Async (psycopg3 / aiosqlite)
                    ▼
+-----------------------------------------------------------------------+
|                    NEON DB (PostgreSQL 16 + SSL)                      |
|  organizations, users, workers, devices, sensor_readings,             |
|  ai_assessments, alerts, recommendations, simulation_sessions, audits |
+-----------------------------------------------------------------------+
```

---

## 2. End-to-End Data Flow

1. **Data Generation / Ingestion:**
   - Either a real/mocked wearable posts to `POST /api/v1/sensor-data/batch` OR the `SimulationEngine` (`backend/app/simulation/engine.py`) generates synthetic time-series sensor packets.
   - Both paths feed into the same `sensor_service` ingestion pipeline.
2. **Validation & Persistence:**
   - Pydantic v2 schemas validate timestamps, bounds, and batch sizes (`SENSOR_BATCH_MAX = 500`).
   - Readings are persisted to `sensor_readings` with `source`, `timestamp` (UTC), and `quality_status`.
3. **Feature Extraction & AI Inference:**
   - `feature_pipeline.py` computes windowed statistical features matching `ml/src/feature_engineering.py`.
   - `inference_service.py` runs the loaded Random Forest model (`model_loader.py`) to classify physical activity and return class probabilities.
4. **Recovery Risk & Explainability:**
   - `risk_engine.py` evaluates transparent heuristic rules (activity intensity, duration, break history, sensor freshness).
   - `explainability.py` attaches human-readable `reason_codes` and feature contributions.
5. **Alerts & Recommendations:**
   - `alert_service.py` creates persistent `Alert` records when thresholds are exceeded.
   - `recommendation_service.py` proposes breaks or task rotations (`Recommendation` records) for supervisor approval/rejection.
6. **Real-Time Delivery:**
   - `ConnectionManager` pushes an organization-scoped JSON event envelope over `/ws` to connected Next.js dashboards.

---

## 3. Complete File Structure & Key Functions

### Root & Deployment
| Path | Purpose |
| :--- | :--- |
| `render.yaml` | Render Blueprint for deploying the FastAPI backend |
| `docker-compose.yml` | Local multi-container setup (PostgreSQL, Redis, Backend, Frontend) |
| `Makefile` | Developer shortcuts (`setup`, `dev`, `test`, `lint`, `migrate`, `train`) |
| `.env.example` | Documented environment variable template |
| `.github/workflows/ci.yml` | CI pipeline (backend pytest, frontend typecheck & build) |
| `.github/workflows/security.yml` | Security scanning (Bandit, dependency checks) |

### Backend (`backend/app/`)
| Module / File | Key Classes & Functions |
| :--- | :--- |
| `main.py` | `create_app()`, `lifespan()` (DB init, demo seeding, model loading, graceful shutdown) |
| `core/config.py` | `Settings`, `get_settings()`, `normalize_database_url()` (Neon DB `psycopg` support) |
| `core/security.py` | `get_password_hash()`, `verify_password()`, `create_access_token()`, `decode_token()` |
| `core/permissions.py` | `Role`, `require_roles()` RBAC dependency |
| `core/logging.py` | `configure_logging()`, `get_logger()` (structured JSON logging with redaction) |
| `db/session.py` | `get_engine()`, `get_session_factory()`, `get_db()`, `check_db_health()` |
| `api/v1/auth.py` | `login()`, `logout()`, `me()` |
| `api/v1/workers.py` | `list_workers()`, `create_worker()`, `get_worker()`, `update_worker()`, `worker_history()` |
| `api/v1/sensor_data.py` | `ingest_batch()`, `get_worker_sensor_data()`, `get_worker_activity()` |
| `api/v1/analytics.py` | `overview()`, `workforce()`, `activity()`, `data_quality()` |
| `api/v1/alerts.py` | `list_alerts()`, `get_alert()`, `acknowledge_alert()`, `resolve_alert()` |
| `api/v1/simulation.py` | `start_simulation()`, `pause_simulation()`, `resume_simulation()`, `stop_simulation()`, `reset_simulation()` |
| `api/v1/scheduling.py` | `list_shifts()`, `list_recommendations()`, `approve_recommendation()`, `reject_recommendation()` |
| `api/v1/health.py` | `liveness()`, `readiness()` |
| `ai/feature_pipeline.py` | `extract_window_features()`, `validate_feature_vector()` |
| `ai/model_loader.py` | `ModelLoader.load()`, `get_model()` |
| `ai/inference_service.py` | `predict_activity()` |
| `ai/risk_engine.py` | `evaluate_recovery_risk()` |
| `ai/explainability.py` | `explain_prediction()`, `format_reason_codes()` |
| `simulation/engine.py` | `SimulationManager.start()`, `pause()`, `resume()`, `stop()`, `_run_loop()` |
| `simulation/worker_generator.py` | `generate_synthetic_workers()` |
| `simulation/sensor_generator.py` | `generate_sensor_reading()` |

### Machine Learning (`ml/src/`)
| File | Key Functions |
| :--- | :--- |
| `download_data.py` | `download_pamap2()` — fetches UCI PAMAP2 dataset |
| `validate_data.py` | `validate_raw_files()` — checks schema, missing channels, subject IDs |
| `preprocess.py` | `clean_and_window()` — resamples and segments sensor streams |
| `feature_engineering.py` | `compute_features()` — statistical features aligned with backend |
| `train.py` | `train_random_forest()` — subject-independent split training |
| `evaluate.py` | `evaluate_model()` — outputs `ml/reports/metrics.json` |
| `explain.py` | `compute_feature_importance()` — SHAP / tree feature attributions |
| `export_model.py` | `export_joblib()` — saves `ml/artifacts/activity_model.joblib` |

### Frontend (`frontend/src/`)
| Directory / File | Purpose |
| :--- | :--- |
| `app/login/page.tsx` | Authentication page with Zod + React Hook Form |
| `app/dashboard/page.tsx` | Shift overview, active alerts, workload trends, live WebSocket updates |
| `app/workers/page.tsx` & `[workerId]/page.tsx` | Worker directory (search/filter/pagination) and individual detail + XAI panel |
| `app/simulation/page.tsx` | Live simulation controls (start, pause, resume, stop, reset, scenarios) |
| `app/analytics/page.tsx` | Workforce analytics, activity distribution, CSV export |
| `app/alerts/page.tsx` | Alert triage, severity filters, acknowledge & resolve workflows |
| `app/scheduling/page.tsx` | Shift overview & supervisor approval/rejection of task rotations |
| `app/devices/page.tsx` & `integrations/page.tsx` | Device registry and integration status |
| `app/settings/page.tsx` & `admin/page.tsx` | Organization, policy, and system health administration |
| `lib/api-client.ts` | Typed fetch wrapper for `/api/v1/*` |
| `lib/auth.ts` | Auth context, token/session helpers, RBAC route guards |
| `vercel.json` | Vercel deployment configuration |
