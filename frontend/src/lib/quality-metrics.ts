/**
 * Verified engineering evidence for the Quality page and Overview monitor.
 *
 * These constants mirror `docs/metrics/coverage-summary.json` and the final
 * verification matrix in `docs/final-report.md`. They are intentionally static:
 * the browser cannot run CI, and no value here is inferred from simulated data.
 */

export interface TestSuiteMetric {
  name: string;
  layer: string;
  tests: number;
  /** Statement coverage percentage, or null for suites without unit coverage. */
  coverage: number | null;
  command: string;
  note: string;
}

export interface VerificationCheck {
  label: string;
  detail: string;
  status: "passed" | "measured";
}

export const QUALITY_VERIFIED_AT = "2026-11-28";

export const TEST_SUITES: TestSuiteMetric[] = [
  {
    name: "Backend API",
    layer: "FastAPI routes, services and security",
    tests: 15,
    coverage: 74.74,
    command: "python -m pytest -q --cov=app",
    note: "71 application files measured; 2,302 of 3,080 statements covered.",
  },
  {
    name: "ML pipeline",
    layer: "Feature contract, validation and inference",
    tests: 11,
    coverage: 37.35,
    command: "python -m pytest -q --cov=src",
    note: "8 source files measured. CLI/data-prep scripts are included, so this is a conservative figure.",
  },
  {
    name: "Frontend unit",
    layer: "API client, auth, formatters, RBAC and WebSocket",
    tests: 21,
    coverage: 87.09,
    command: "npm test -- --runInBand --coverage",
    note: "Statement coverage shown; line coverage is 88.73% across 5 library files.",
  },
  {
    name: "Playwright e2e",
    layer: "Browser workflows and console regressions",
    tests: 10,
    coverage: null,
    command: "npm run test:e2e",
    note: "Covers auth, deep-link return, RBAC, simulation and console regressions.",
  },
];

export const TOTAL_TESTS = TEST_SUITES.reduce((sum, suite) => sum + suite.tests, 0);

export const COVERAGE_CHARTS = TEST_SUITES.filter(
  (suite): suite is TestSuiteMetric & { coverage: number } => suite.coverage !== null
).map((suite) => ({
  name: suite.name.replace(" unit", "").replace(" API", ""),
  coverage: Number(suite.coverage.toFixed(1)),
}));

export const VERIFICATION_CHECKS: VerificationCheck[] = [
  { label: "Typecheck", detail: "npm run typecheck — no diagnostics", status: "passed" },
  { label: "Production build", detail: "npm run build — compiled successfully", status: "passed" },
  { label: "API smoke", detail: "python scripts/smoke_api.py — SMOKE TEST PASSED", status: "passed" },
  { label: "Compose config", detail: "docker compose config --quiet — exit 0", status: "passed" },
  { label: "Browser console", detail: "0 console errors and 0 HTTP 4xx in final walkthrough", status: "passed" },
  { label: "Coverage thresholds", detail: "Reported, not enforced as CI gates", status: "measured" },
];

export const SMOKE_SNAPSHOT = {
  sessionId: "f8b0d2b7-faea-47b6-8ef0-dee8c7ba6bba",
  approvalId: "58f5c5a7-252b-4a01-89eb-43c87b9ce0da",
  scenarios: 8,
  events: 60,
  alerts: 126,
  openAlerts: 126,
  recommendations: 360,
  pendingRecommendations: 359,
  auditEvents: 100,
  workersRemoved: 6,
};

export const QUALITY_CAVEAT =
  "Coverage is a measurement, not a quality guarantee. No thresholds are enforced in CI, and the ML figure includes CLI/data-prep scripts that are exercised by the pipeline rather than unit tests.";
