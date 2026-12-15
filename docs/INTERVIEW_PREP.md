# HumanFirst AI — Interview Preparation Guide

Use this guide to prepare for technical interviews, academic viva/defense, and system design discussions about **HumanFirst AI**.

---

## 1. Elevator Pitch & Core Problem

**Q: What is HumanFirst AI and why did you build it?**
> HumanFirst AI is an Industry 5.0 worker wellbeing and adaptive scheduling platform. Unlike Industry 4.0 systems that treat workers as productivity metrics, HumanFirst AI uses wearable sensor data, machine learning activity recognition, and transparent recovery-risk heuristics to recommend personalized breaks and task rotations—always keeping a human supervisor in the loop.

**Q: What makes it "Industry 5.0" instead of "Industry 4.0"?**
- **Industry 4.0** focuses on automation, IoT, and maximizing throughput.
- **Industry 5.0** places human wellbeing, resilience, and human-centricity at the center of industrial operations. Our platform explicitly forbids using physiological data for worker ranking or automated firing/disciplinary actions, and requires supervisor approval for all scheduling changes.

---

## 2. Architecture & Backend Design

**Q: Why did you choose a Modular Monolith instead of Microservices?**
- For an MVP and academic/industrial pilot, a modular monolith (`backend/app/api`, `services`, `ai`, `simulation`, `db`) gives us clean domain boundaries without network overhead, distributed transactions, or operational complexity (no Kafka/Kubernetes needed). If scale demands it later, `ai/` or `simulation/` can be extracted into separate services because they already communicate through service interfaces.

**Q: How does your async database layer work, and how did you handle local vs. cloud databases?**
- We use **SQLAlchemy 2.0 Async** (`AsyncEngine`, `AsyncSession`).
- Locally, `DATABASE_URL` defaults to `sqlite+aiosqlite:///./data/humanfirst.db` with WAL mode (`PRAGMA journal_mode=WAL`) and `busy_timeout=30000` so the background simulation writer and API readers don't lock each other.
- In production (Render + Neon DB), `config.py` normalizes `postgresql://` or `postgres://` to `postgresql+psycopg://` (using `psycopg3` binary) with `pool_pre_ping=True` and SSL (`sslmode=require`).

**Q: How do you prevent blocking the FastAPI event loop during simulation or AI inference?**
- The simulation engine runs as an `asyncio` background task managed by a single `SimulationManager` with cancellation, concurrency bounds, and configurable speed.
- AI inference uses a pre-loaded `joblib` Random Forest model in memory (`model_loader.py`), avoiding disk I/O per request.

---

## 3. AI, ML & Explainability

**Q: What dataset did you use and how did you prevent data leakage?**
- We used the **PAMAP2 Physical Activity Monitoring** dataset (UCI ML Repository).
- **Preventing leakage:** Time-series windows from the same participant are never split across train and test sets. We use **subject-independent splits** (GroupKFold / Leave-One-Subject-Out style) so the model is evaluated on unseen workers.

**Q: Why separate Activity Classification (ML) from Recovery Risk (Heuristic Rules)?**
- PAMAP2 has ground-truth labels for *physical activities* (walking, standing, sitting, ascending stairs, etc.), **not** clinical fatigue labels.
- Claiming an activity classifier "detects fatigue" would be scientifically dishonest. Instead:
  1. The **Random Forest** classifies physical activity with class probabilities.
  2. The **Risk Engine** (`risk_engine.py`) applies transparent, configurable rules (sustained high-intensity duration, time since last break, heart-rate deviation if available, sensor quality) and outputs `risk_level`, `reason_codes`, and `ruleset_version`.

**Q: How does Explainability (XAI) work in your platform?**
- Every prediction distinguishes **observed measurements**, **derived features**, **model predictions**, and **rule-based indicators**.
- For tree-based models, we support feature-importance / SHAP-style contributions, and for risk rules we return exact human-readable `reason_codes` (e.g., *"Extended high-intensity activity without a recorded break; heart-rate unavailable so physiological signals excluded"*).

**Q: What happens if sensor data is missing or stale?**
- We never generate a falsely confident risk prediction. Each reading has a quality/freshness status, and missing channels are explicitly flagged in `data_quality` and surfaced in the UI.

---

## 4. Security & Privacy

**Q: How did you prevent IDOR (Insecure Direct Object References)?**
- Every worker-scoped endpoint (`GET /workers/{worker_id}`, `GET /workers/{worker_id}/sensor-data`, etc.) calls `worker_service.assert_worker_access(user, worker_id)` **and** `await worker_service.get_worker(db, user.org_id, worker_id)`. A `worker` role can only access their own `worker_id`; `supervisor` and `admin` are scoped to their `org_id`.

**Q: How are secrets handled?**
- Secrets (`AUTH_SECRET_KEY`, `DATABASE_URL`) are loaded from environment variables via Pydantic `BaseSettings`, never hardcoded in frontend code or committed to Git.
- Structured JSON logs (`structlog`) redact sensitive headers and tokens.

---

## 5. Frontend & Real-Time Updates

**Q: How do real-time updates work without polling?**
- The backend exposes an authenticated WebSocket endpoint (`/ws`) managed by `ConnectionManager`.
- When the simulation or ingestion pipeline persists new activity, alerts, or recommendations, it broadcasts a structured event envelope (`event_id`, `event_type`, `timestamp`, `source`, `organization_id`, `payload`) filtered by organization.
- Important state changes are always persisted in PostgreSQL first—WebSockets are never the sole source of truth.

---

## 6. Deployment & DevOps

**Q: Explain your cloud deployment architecture.**
- **Frontend on Vercel:** Next.js 15 app with `next.config.ts` rewrites proxying `/api/v1/*` to `BACKEND_ORIGIN`.
- **Backend on Render:** Python 3.12 FastAPI service configured via `render.yaml` with `/health/live` health checks.
- **Database on Neon DB:** Serverless PostgreSQL with SSL.
- **CI/CD:** GitHub Actions runs `pytest`, `tsc --noEmit`, `next build`, and security checks (`bandit`) on every push/PR.
