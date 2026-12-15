# Known limitations

This file explicitly records what the MVP does not do. Do not remove these caveats when presenting the project.

## AI and safety

- The classifier is trained on the public PAMAP2 dataset: 9 healthy adults performing a controlled protocol. Generalization to industrial workers, PPE, older workers, diverse body types, or different sensor placements is unverified.
- Activity recognition is not fatigue recognition. The risk score is a transparent heuristic over activity duration/intensity, heart-rate thresholds, data quality and break context.
- There has been no clinical, ergonomic, occupational-safety, or regulatory validation.
- SHAP feature attributions are statistical associations, not causal biomechanics.
- The measured local p95 single-window inference latency was `129.473 ms`. The evaluation config's `target_p95_ms: 15.0` was not achieved. This is a local measurement, not an SLA.
- Class imbalance remains; `class_weight="balanced_subsample"` helps but does not eliminate weaker minority-class performance.
- Model artifacts are gitignored. A fresh clone must regenerate them; until then readiness reports `model_loaded=false` and inference uses a labelled heuristic fallback.

## Data and simulation

- No real wearable, vendor SDK, MQTT broker, or production device stream is integrated.
- All demo workers, devices, readings, alerts and recommendations are synthetic and labelled `is_simulated`.
- Synthetic worker/device UUIDs are session-scoped, but the system is not designed for persistent longitudinal real-worker identities.
- Simulation events are generated through the real ingestion path, but signal realism is intentionally simplified.
- Reset removes generated session data; audit records of human decisions remain by design.
- Concurrent simulation and API load beyond the local smoke scenario has not been benchmarked.

## Application and security

- Access tokens are in browser memory only. There is no HttpOnly refresh-cookie rotation, replay detection, or session revocation UI.
- Refresh-token creation exists, but rotation is not implemented.
- Redis is present in Compose but not required or used for caching by the MVP.
- Celery is installed but no worker tasks are used; simulation runs as in-process asyncio tasks.
- Integration endpoints are status/test stubs, not production connectors.
- System health is admin-only and intentionally does not expose infrastructure secrets.
- The seeded credentials are public demo credentials and must never be reused.
- The full Docker Compose stack was configuration-validated only; containers were not started in this workspace.

## Engineering and operations

- This is a prototype/modular monolith, not a horizontally scaled service architecture.
- Only one initial Alembic migration exists. Local startup also creates missing tables from ORM metadata.
- CI's Ruff and Bandit steps are informational (`continue-on-error: true`), not blocking gates. Coverage is uploaded as an artifact but has no enforced threshold.
- Logs are structured but there is no centralized log store, tracing, or external alerting stack. The Overview and Quality pages are in-app monitors over live endpoints and verified test evidence, not a production observability platform.
- The repository root in this workspace is `C:\`; use `git status --short -- .` from the project directory to avoid unrelated drive-root entries.
- The project has no commits yet in this workspace; all implementation changes are currently uncommitted.

## Ethical use

- Do not use this system for individual disciplinary scoring, productivity punishment, or covert surveillance.
- Do not present heuristic indicators as diagnoses or safety guarantees.
- Keep the human-in-the-loop approval step intact.
- Use clear SIMULATED and NON-CLINICAL labels in every demonstration.
