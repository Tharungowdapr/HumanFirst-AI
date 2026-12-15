# Verification metrics

Verified locally on 2026-11-28. Machine-readable totals are in `docs/metrics/coverage-summary.json`.
The UI mirrors these values in `/quality` and on the Overview dashboard; no value is inferred from simulated telemetry.

| Layer | Command | Tests | Statement coverage | Notes |
|---|---|---:|---:|---|
| Backend | `cd backend && python -m pytest -q --cov=app` | 15 passed | 74.74% | 71 files, 2,302 / 3,080 statements |
| ML | `cd ml && python -m pytest -q --cov=src` | 11 passed | 37.35% | 8 files, 353 / 945 statements; includes CLI/data-prep scripts |
| Frontend | `cd frontend && npm test -- --runInBand --coverage` | 21 passed in 5 suites | 87.09% | Lines 88.73%, functions 86.11%, branches 61.4% |
| Playwright | `cd frontend && npm run test:e2e` | 10 passed | not instrumented | Browser workflows, including deep-link sign-in return and duplicate-key console regression |

## Other verified gates

| Gate | Result |
|---|---|
| `cd frontend && npm run typecheck` | passed, no diagnostics |
| `cd frontend && npm run build` | compiled successfully; 17 static pages generated, including `/model` and `/quality` |
| `python scripts/smoke_api.py` | `SMOKE TEST PASSED` |
| `AUTH_SECRET_KEY=local-compose-check-only docker compose config --quiet` | exit `0` |
| Final browser walkthrough | `dark=true`, `consoleErrors: []`, `httpErrors: []` |

## Reproducing coverage

```bash
make coverage
```

The CI workflow now runs the same coverage commands and uploads:

- `backend/coverage.xml`
- `ml/coverage.xml`
- `frontend/coverage/coverage-summary.json`

## How to read the numbers

- Tests passed means the exact local command exited successfully; it is not a claim about unseen environments.
- Coverage is measured by Jest/Istanbul or `pytest-cov` against real source files. No threshold is enforced in CI, so low coverage is shown honestly rather than hidden behind a green badge.
- The ML figure includes scripts such as `download_data.py`, `preprocess.py` and `explain.py`, which are exercised by the pipeline workflow rather than unit tests. It is a conservative package-wide number, not the coverage of the inference module alone.
- Browser console and HTTP results come from the final signed-in walkthrough: Overview → Model → Live Simulation → worker explanation → session reset → Workers.
