# Security notes

This document describes the security controls implemented in the MVP and the gaps that must be addressed before any real deployment.

## Implemented controls

### Authentication

- Email/password login issues short-lived HS256 access and refresh JWTs.
- Passwords are hashed with passlib/bcrypt.
- `/auth/me` validates the bearer token and returns active user identity.
- Login attempts are rate-limited by client IP through `login_limiter`.
- WebSocket connections authenticate a short-lived access token from the query string and close with code `4401` on invalid credentials.

### Token storage

The frontend keeps the access token in an in-memory module variable (`frontend/src/lib/auth.ts`). It is deliberately not written to `localStorage` or `sessionStorage`, reducing exposure to persistent script access. A reload ends the session.

This is a demo trade-off: there is no HttpOnly refresh-cookie rotation. Do not treat the current browser auth flow as production-grade.

### Authorization

RBAC is enforced server-side through `require_permission(...)` dependencies. Roles are `worker`, `supervisor`, `operator`, and `admin`. Highlights:

- Workers can view only their own data.
- Supervisors can view workforce data, approve/reject recommendations, and run/stop/reset simulated sessions for the documented browser demo.
- Operators can run simulations and manage devices/integrations, but cannot approve recommendations or access admin system health.
- Admins have all permissions, including audit logs, settings, users, and model management.

Frontend navigation uses the same permission strings for convenience only; every sensitive endpoint checks permissions again.

### Organization scoping

Users, workers, devices, sessions, alerts, assessments, and WebSocket connections carry organization identifiers. WebSocket fan-out skips connections from other organizations and applies permission checks before queueing events.

### Audit trail

`record_audit(...)` writes significant actions such as recommendation approval/rejection. `GET /api/v1/admin/audit-logs` is admin-only. The smoke test verifies that a human approval appears in the audit trail.

### Input validation and error handling

- Pydantic validates request bodies and query parameters.
- Sensor ingestion validates known metric types, quality bounds, timestamps and required identifiers.
- Application exceptions are converted to structured responses without returning stack traces.
- Unexpected errors are logged server-side with request IDs, not secrets.

### Transport and compose

- CORS origins are configurable via `CORS_ORIGINS`.
- Browser code uses relative `/api/v1` paths; Next.js rewrites them server-side to `BACKEND_ORIGIN`.
- Docker Compose requires `AUTH_SECRET_KEY` to be set through `.env`.
- Sensitive files and local databases are gitignored.

## Important gaps

Before production use, add or verify:

1. HTTPS everywhere and secure cookie flags.
2. HttpOnly refresh cookies with rotation, replay detection and device/session revocation.
3. Secret management; replace demo credentials and the placeholder secret.
4. Rate limiting beyond login, especially ingestion and WebSocket connection attempts.
5. Per-organization data retention, deletion and export policies.
6. Database backups, migrations in deployment, and least-privilege DB roles.
7. Model artifact signing/version pinning and rollout controls.
8. Observability with alerting on readiness, error rates and queue saturation.
9. Independent safety, ergonomics, privacy and fairness review before worker-facing use.
10. Legal review of employee monitoring in the target jurisdiction.

## Reporting a vulnerability

Do not open a public issue with exploit details. Report privately to maintainers with a redacted title and enough information to reproduce without exposing real worker data or credentials.

## Demo credential warning

The seeded `.example.com` accounts and passwords are public by design. They are unsuitable for any shared or production environment.
