# Final engineering report

Date: 2026-11-28  
Scope: the `humanfirst-ai` project directory only.

## Outcome

A complete, locally runnable HumanFirst AI MVP is implemented in this repository. It includes a FastAPI backend, Next.js frontend, PAMAP2 ML pipeline, synthetic workforce simulator, explainable heuristic risk engine, authenticated WebSockets, RBAC, audit logging, Alembic migration, CI, Docker Compose configuration, and automated tests.

All verification commands below were run against the workspace. No real worker data or physical wearable was used.

## Goal-focused UI pass (2026-11-27)

The UI was simplified around three questions a first-time user actually has:

1. **What is this project?** → `/dashboard` is now a one-minute introduction with goal cards, plain-language KPI definitions, a five-step pipeline, live state, two simple charts and an explicit non-clinical disclaimer.
2. **How does the model work?** → new `/model` page shows the verified PAMAP2 dataset facts, held-out metrics, per-class F1, top SHAP features, rules/reason-code explanation, live runtime metadata and limitations.
3. **Can I see it work?** → `/simulation` keeps a simple Configure → Start → Watch → Review → Reset strip around the existing controls.

Supporting changes:

- Dark mode is the default; the theme toggle remains available.
- Navigation is grouped as **Start here** (Overview, Model, Live Simulation), **Review** and **System**.
- Worker detail explanations are now labelled cards for observations, derived features, prediction probabilities, triggered rules, reason codes and actions. Raw JSON blocks were removed.
- No new chart or diagram dependency was introduced; the pipeline uses small CSS cards and existing Lucide icons.
- The console duplicate-key error was fixed at both the API query and UI boundary (defect 12 below).

### Visual and interaction polish (2026-11-28)

A second pass refined the same three-page story without adding dependencies or changing verified metrics:

- Shared surfaces now use softer card radii, subtle shadows, a highlighted hero treatment, consistent controls and reusable score bars.
- `/dashboard` has a stronger current-state panel, clearer KPI rhythm, chart legends/tooltips, richer empty states with actions and easier-to-scan event/proposal rows.
- `/model` highlights headline metrics, flags the unmet experimental p95 target, adds relative F1 and SHAP bars, and presents limitations as an explicit callout.
- `/simulation` highlights the active pipeline step from session state, groups form fields into run setup and data conditions, adds a clear-selection action and status-coloured session chips.
- Worker detail KPI cards now include a heuristic-score bar, probability bars and numbered explanation steps, while keeping the non-clinical disclaimer prominent.
- The sidebar and shared empty/status components received small active-state and contrast refinements.

### Engineering evidence pass (2026-11-28)

A third pass made the verification work visible in the product itself:

- `/quality` presents verified test counts, measured coverage, CI gates, smoke IDs and caveats in one place, using existing Recharts/Lucide dependencies only.
- The Overview dashboard now has an **Operations monitor** (public readiness probe, live channel, event throughput, risk buckets and alert severity) and a **Build & quality monitor** (test counts, coverage bars and release gates).
- Four WebSocket lifecycle tests were added, raising the frontend unit suite from 17 to 21 tests and its statement coverage from 58.06% to 87.09%.
- CI now runs coverage commands for backend, ML and frontend and uploads summary artifacts; `make coverage` reproduces them locally.
- The frontend rewrites `/health/*` as well as `/api/v1/*`, so the dashboard can show the real readiness payload without an admin-only endpoint.
- A refresh or a deep link to `/simulation` still requests sign-in (tokens stay in memory), but the login screen now names the destination and returns there after a successful sign-in. A new e2e test covers this flow.

## Verified environment and artifacts

- Python 3.12 was used in this workspace; project metadata requires Python 3.11+.
- Next.js 15.5.29 was built successfully with Node/npm.
- Docker Compose v5.5.1 validated the Compose file.
- PAMAP2 SHA-256 verified: `76b3580bd5a804121f507717cb498c66a312ef5c774f4a78ac470e6558add352`.
- Preprocessing: 2,872,533 raw rows → 1,528,829 clean rows across 9 subjects and 10 activities.
- Feature engineering: 15,207 windows × 73 features.
- Train/test split: 11,360 windows from subjects `[101,102,103,104,105,106,109]`; 3,847 windows from held-out subjects `[107,108]`.
- Runtime artifacts: `activity_model.joblib`, `feature_pipeline.joblib`, `label_encoder.joblib`, `model_metadata.json`.
- Model version label: `pamap2-rf-v1.0.0`.

## Fresh data and ML pipeline rerun

The full pipeline was rerun after re-downloading the dataset with `--force`:

```bash
cd ml
python src/download_data.py --output-dir data/raw --force
Expand-Archive -Path data/raw/PAMAP2_Dataset.zip -DestinationPath data/raw -Force   # Windows nested archive
python src/validate_data.py --data-dir data/raw --report-dir reports
python src/preprocess.py --data-dir data/raw --output-dir data/processed
python src/feature_engineering.py --input-file data/processed/pamap2_combined.parquet --output-dir data/processed
python src/train.py --config configs/activity_baseline.yaml
python src/evaluate.py --config configs/evaluation.yaml
python src/explain.py
python src/export_model.py --artifacts-dir artifacts
```

Results:

- Download: 656.3 MB archive, ZIP structure valid, SHA-256 `76b3580bd5a804121f507717cb498c66a312ef5c774f4a78ac470e6558add352`.
- Nested extraction: 9 `subject*.dat` files in `PAMAP2_Dataset/Protocol`.
- Validation: 9 subjects, 2,872,533 raw rows, 13 original activities, no validation issues.
- Preprocessing: 1,528,829 clean rows (53.2% retained), 10 supported activities.
- Feature engineering: 15,207 windows × 73 features; no windows dropped for NaN threshold; 67 dropped for majority threshold.
- Training: 11,360 train windows, 3,847 test windows; holdout accuracy `0.8576`, macro F1 `0.8531`.
- Evaluation: p95 latency `129.473 ms`.
- Explainability: SHAP artifacts regenerated from 200 samples × 73 features.
- Export: `✓ Export validation passed (predicted=lying, proba_sum=1.0)`.
- Metadata: `trained_at=2026-11-26T17:50:48.665271+00:00`, `export_validated_at=2026-11-26T17:52:49.171072+00:00`.

## Verified ML metrics

From `ml/reports/metrics.json`:

| Metric | Value |
|---|---:|
| Accuracy | `0.8576` |
| Macro precision | `0.8741` |
| Macro recall | `0.8523` |
| Macro F1 | `0.8531` |
| Weighted F1 | `0.8566` |
| Mean latency | `111.184 ms` |
| p50 latency | `110.434 ms` |
| p95 latency | `129.473 ms` |

The evaluation config's target p95 was `<15 ms`. The measured local p95 was `129.473 ms`; this is reported as a local measurement, not an SLA. No metric was invented or adjusted.

## Final verification matrix

All commands were run from the project directory unless stated otherwise.

| Command | Result |
|---|---|
| `cd backend && python -m pytest -q` | `15 passed, 5 warnings in 20.90s` |
| `cd backend && python -m pytest -q --cov=app` | 74.74% statement coverage (2,302 / 3,080) |
| `cd ml && python -m pytest -q` | `11 passed, 14 warnings in 32.82s` |
| `cd ml && python -m pytest -q --cov=src` | 37.35% statement coverage (353 / 945) |
| `cd frontend && npm run typecheck` | passed, no diagnostics |
| `cd frontend && npm test -- --runInBand --coverage` | `5` suites, `21` tests passed in `1.139 s`; 87.09% statements, 88.73% lines |
| `cd frontend && npm run build` | compiled successfully; 17 static pages generated, including `/model` and `/quality` |
| `cd frontend && npm run test:e2e` | `10 passed`, including deep-link sign-in return and duplicate-key console regression |
| `python scripts/smoke_api.py` | `SMOKE TEST PASSED` |
| `AUTH_SECRET_KEY=local-compose-check-only docker compose config --quiet` | exit `0` |
| `GET /health/ready` | `status=ready`, `database=healthy`, `model_loaded=true`, `model_version=pamap2-rf-v1.0.0` |

Coverage is reported, not enforced as a CI threshold. Machine-readable totals are in `docs/metrics/coverage-summary.json`; the full explanation is in `docs/verification-metrics.md`.

An earlier e2e attempt failed because a production build replaced `.next` underneath a running dev server, returning 500 pages. After removing `.next` and letting Playwright start a fresh dev server, the full suite passed. The new console-error test also initially used `page.goto("/workers")`, which cleared the intentionally in-memory session; it now navigates through the sidebar link.

Earlier in this work, `alembic upgrade head` and `alembic downgrade base` were also verified on a fresh SQLite database.

### Smoke workflow detail

The final smoke run produced:

```text
[ok] readiness: database=healthy, model_loaded=True, model_version=pamap2-rf-v1.0.0
[ok] login: admin@humanfirst.example.com (admin)
[ok] scenarios available: 8
[ok] simulation started: f8b0d2b7-faea-47b6-8ef0-dee8c7ba6bba (SIMULATED DATA)
[ok] events generated: 60
[ok] recent events returned: 6; payload is_simulated flags=['True']
[ok] alerts: total=126, open=126
[ok] recommendations: total=360, pending=359
[ok] human approval recorded for recommendation 58f5c5a7-252b-4a01-89eb-43c87b9ce0da
[ok] audit trail contains recommendation.approved (100 events)
[ok] simulation stopped and reset: deleted=True, workers_removed=6
SMOKE TEST PASSED — all generated data was SIMULATED and heuristic-only.
```

### WebSocket verification

A direct authenticated client connected to `/api/v1/ws?token=<access JWT>` after the fix. The backend log showed the connection accepted with no `TypeError`. After the Playwright e2e run, a scan of the current backend log found no `unhashable type`, `TypeError`, `Traceback`, `status=503`, or `Database error` entries. During the supervisor browser walkthrough, the simulation page showed `Live 37 events`; 37 WebSocket envelopes were observed from the started simulated session.

### Final UI capture

Five dark-mode screenshots were captured from the running app after the engineering-evidence pass. The browser walkthrough covered Overview → Model → Live Simulation → worker explanation → Quality → session reset → Workers. It recorded `dark=true`, `consoleErrors: []` and `httpErrors: []`; the reset path produced no HTTP 4xx responses.

A browsable gallery is available at `docs/screenshots/index.html`.

| Page | Screenshot |
|---|---|
| Intro dashboard with operations and build monitors | `docs/screenshots/01-overview.png` |
| Model details | `docs/screenshots/02-model.png` |
| Live simulation | `docs/screenshots/03-simulation.png` |
| Worker explanation | `docs/screenshots/04-worker-explanation.png` |
| Quality and verification | `docs/screenshots/05-quality.png` |

## Defects found and fixed

Verification was not a rubber stamp. These real defects were found and corrected:

1. **Runtime scaler mismatch:** training fitted a `StandardScaler`, but runtime inference and SHAP used raw features. `ModelLoader`, `InferenceService`, `ExplainabilityService` and startup now load/apply `feature_pipeline.joblib`. Regression tests cover both scaled and no-scaler paths.
2. **Unhashable WebSocket `Connection`:** authentication succeeded, then `self._connections.add(conn)` raised `TypeError: unhashable type: 'Connection'`. The dataclass now uses `eq=False` to preserve identity hashing. Two manager regression tests were added.
3. **Simulation stop/reset SQLite deadlock:** the control-plane request held a DB read transaction while awaiting cancellation of the background writer, causing `OperationalError` and HTTP 503 after ~33 seconds. Stop/reset now cancel and drain the writer before opening their transaction. The smoke workflow passes stop/reset.
4. **Login bootstrap:** `/auth/me` was called before the new token was available to the API client. The client now accepts an explicit bootstrap token.
5. **Timestamp normalization:** naive and timezone-aware sensor timestamps could not be mixed in feature extraction; timestamps are normalized to UTC-aware values.
6. **Simulation identity collisions:** synthetic worker/device UUIDs are now scoped by session, so seed reuse cannot collide with stale workers.
7. **Approval correctness:** approval/rejection is encoded in the endpoint; the optional body value cannot override it, and successful decisions are committed and audited.
8. **Event continuity:** live events keep a bounded in-memory tail; completed/restarted sessions reconstruct event shape from persisted assessments.
9. **Reset completeness:** confirmed reset deletes session-scoped readings, assessments and generated worker records.
10. **Documentation drift:** stale README/CONTRIBUTING/ML report claims were replaced with verified facts.
11. **Supervisor simulation RBAC mismatch:** the frontend showed **Live Simulation** to supervisors, but backend simulation endpoints required `run:simulation`, which was not granted to the supervisor role. The integrated browser walkthrough exposed `403 Permission denied: run:simulation`. `backend/app/core/permissions.py` now grants `RUN_SIMULATION` and `MANAGE_SIMULATION` to supervisors, a regression test verifies scenario and session access, and `docs/security.md` was updated. The supervisor can now start/stop/reset the documented simulated demo from the UI.
12. **React duplicate-key console error:** `/workers` used PostgreSQL-only `DISTINCT ON (worker_id)` for its latest-assessment join. SQLite degenerated this to `DISTINCT` over all selected columns, so a worker with several assessments was returned once per assessment and rendered with the same `key` (reported UUID `e3ac9969-6bbf-5734-a3d4-607225fe3029` had 12 assessments). The query now uses portable `ROW_NUMBER() OVER (PARTITION BY worker_id ORDER BY assessed_at DESC, id DESC)`; the UI also dedupes defensively by worker id. A backend regression test ingests two assessment batches for one worker and asserts a single list row; a Playwright test opens `/workers` and asserts no `Encountered two children with the same key` console error.
13. **Stale simulation session 404s:** selecting a recent-session chip after that session was reset made the status/events queries poll a deleted id, producing two console `404` errors; reset itself also refetched the deleted id through a broad query invalidation. Status/events queries now disable retries, a 404 clears the selected session and refreshes the session list, the reset confirmation clears selection before the delete request, and the stale session's cached status/events are removed on success. The final browser verification recorded no console errors and no HTTP 4xx requests during select → reset → `/workers`.

## Delivered documentation

- `README.md` — accurate overview, setup, tests and limitations.
- `CONTRIBUTING.md` — actual commands, structure and review expectations.
- `docs/setup.md` — local and Compose setup plus troubleshooting.
- `docs/architecture.md` — component, data, inference, simulation and security design.
- `docs/api.md` — verified HTTP/WebSocket surface.
- `docs/demo-guide.md` — scripted and browser walkthroughs.
- `docs/verification-metrics.md` — verified test/coverage evidence and reproduction commands.
- `docs/metrics/coverage-summary.json` — machine-readable coverage totals.
- `docs/screenshots/` — browsable gallery of the finished dark-mode UI.
- `docs/security.md` — implemented controls and production gaps.
- `docs/known-limitations.md` — explicit non-validation and scope statement.
- `docs/adr/` — five architecture decision records.
- `docs/diagrams/` — Mermaid system, data-flow and simulation diagrams.
- `ml/reports/` — verified evaluation summary and model card.
- `ml/artifacts/README.md`, `ml/data/README.md` — artifact and dataset contract notes.

## What is intentionally not claimed

- No real wearable integration.
- No clinical or occupational-safety validation.
- No production deployment or container startup verification beyond Compose config validation.
- No achieved p95 `<15 ms` latency target.
- No refresh-token rotation, Celery task workers, Redis caching, or infrastructure monitoring stack.
- No claim that heuristic risk output can prevent injuries or diagnose fatigue.

## Working tree status

All implementation work remains uncommitted. Because the Git repository root is `C:\`, use a project-scoped command from this directory:

```bash
git status --short -- .
```

Verified result: `?? ./`. With `--untracked-files=all`, Git lists the project source, config, test and documentation files as untracked; raw ML data, derived Parquet files, joblib binaries, dependencies and local databases are correctly ignored. Unscoped `git status` emits unrelated drive-root entries and permission warnings.

## Conclusion

The MVP is functional, test-covered, documented and honest about its boundaries. The most important remaining work before any real-world use is independent validation, production security hardening, real device integration, and operational deployment engineering.
