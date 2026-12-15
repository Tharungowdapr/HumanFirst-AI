# API reference

Base URL for local development: `http://127.0.0.1:8000`.

Interactive docs: <http://127.0.0.1:8000/docs>  
OpenAPI JSON: <http://127.0.0.1:8000/openapi.json>

## Health

| Method | Path | Purpose |
|---|---|---|
| GET | `/health/live` | Process liveness; returns `{"status":"ok"}` |
| GET | `/health/ready` | Database and model readiness; `model_loaded` reflects real loader state |

Bare `/health` is intentionally not registered.

## Authentication

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login` | Exchange email/password for access and refresh JWTs |
| GET | `/api/v1/auth/me` | Return current user identity, role and organization |
| POST | `/api/v1/auth/logout` | Client logout notification |

Use `Authorization: Bearer <access_token>` for protected routes. Access tokens are short-lived. The frontend stores them only in memory.

The WebSocket endpoint takes the access token in the query string:

```text
ws://127.0.0.1:8000/api/v1/ws?token=<access JWT>
```

## HTTP endpoints

Generated from the running OpenAPI document on 2026-11-26.

### Workers and devices

| Method | Path |
|---|---|
| GET / POST | `/api/v1/workers` |
| GET | `/api/v1/workers/departments` |
| GET / PATCH | `/api/v1/workers/{worker_id}` |
| GET | `/api/v1/workers/{worker_id}/activity` |
| GET | `/api/v1/workers/{worker_id}/history` |
| GET | `/api/v1/workers/{worker_id}/sensor-data` |
| GET / POST | `/api/v1/devices` |
| GET | `/api/v1/integrations` |
| POST | `/api/v1/integrations/{provider}/test` |

### Ingestion and analytics

| Method | Path |
|---|---|
| POST | `/api/v1/sensor-data/batch` |
| GET | `/api/v1/analytics/overview` |
| GET | `/api/v1/analytics/workforce` |
| GET | `/api/v1/analytics/activity` |
| GET | `/api/v1/analytics/data-quality` |
| GET | `/api/v1/analytics/recent-events` |
| GET | `/api/v1/analytics/export.csv` |

Supported metric types are the 10 PAMAP2 channels:

```text
imu_hand_acc1_x, imu_hand_acc1_y, imu_hand_acc1_z,
imu_hand_gyro_x, imu_hand_gyro_y, imu_hand_gyro_z,
imu_chest_acc1_x, imu_chest_acc1_y, imu_chest_acc1_z,
heart_rate
```

Every simulated reading should set `is_simulated: true` and include the simulation `session_id` where applicable.

### Alerts and scheduling

| Method | Path |
|---|---|
| GET | `/api/v1/alerts` |
| GET | `/api/v1/alerts/{alert_id}` |
| POST | `/api/v1/alerts/{alert_id}/acknowledge` |
| POST | `/api/v1/alerts/{alert_id}/resolve` |
| GET | `/api/v1/scheduling/recommendations` |
| GET | `/api/v1/scheduling/shifts` |
| GET | `/api/v1/scheduling/tasks` |
| GET | `/api/v1/scheduling/assignments` |
| POST | `/api/v1/scheduling/recommendations/{recommendation_id}/approve` |
| POST | `/api/v1/scheduling/recommendations/{recommendation_id}/reject` |

Approval and rejection are encoded in the endpoint. A body `approved` value is optional and is validated only when supplied; it cannot override the endpoint's decision. Approved/rejected actions are committed and audited.

### Simulation

| Method | Path |
|---|---|
| GET | `/api/v1/simulation` |
| GET | `/api/v1/simulation/scenarios` |
| POST | `/api/v1/simulation/start` |
| GET | `/api/v1/simulation/{session_id}` |
| GET | `/api/v1/simulation/{session_id}/events` |
| POST | `/api/v1/simulation/{session_id}/pause` |
| POST | `/api/v1/simulation/{session_id}/resume` |
| POST | `/api/v1/simulation/{session_id}/stop` |
| POST | `/api/v1/simulation/{session_id}/reset` |

Reset requires `?confirm=true`. Scenarios are `normal`, `high_workload`, `no_break`, `device_disconnected`, `missing_measurements`, `sustained_department`, `recovery`, and `uneven_tasks`.

### Settings and admin

| Method | Path |
|---|---|
| GET / PATCH | `/api/v1/settings` |
| GET | `/api/v1/admin/audit-logs` |
| GET | `/api/v1/admin/system-health` |

`/api/v1/admin/system-health` requires `Permission.VIEW_SYSTEM_HEALTH`; operators receive 403.

## WebSocket events

The connection manager broadcasts organization-scoped envelopes:

```json
{
  "event_id": "evt_...",
  "event_type": "assessment.created",
  "timestamp": "2026-11-26T...+00:00",
  "source": "backend",
  "organization_id": "...",
  "payload": {
    "activity_class": "walking",
    "risk_level": "moderate",
    "risk_score": 61.2,
    "reason_codes": ["SUSTAINED_HIGH_ACTIVITY"],
    "is_simulated": true
  }
}
```

A heartbeat is sent when no event arrives within 20 seconds. Slow consumers with full queues are skipped; clients should treat the database-backed list endpoints as authoritative after reconnect.

## Response conventions

- Pydantic models define request and response shapes.
- Validation errors use FastAPI's standard 422 format.
- Application errors include a structured `error` object and appropriate status code.
- List endpoints generally return `items` plus pagination/total fields.
- Simulated payloads include `is_simulated: true` and a non-clinical disclaimer where risk is present.

## Permission summary

| Role | Highlights |
|---|---|
| Worker | View own data, ingest sensor data |
| Supervisor | View workers/analytics/alerts/recommendations; acknowledge/resolve; approve/reject |
| Operator | View analytics/workers/alerts; run/manage simulation; manage devices/integrations; no admin health or approval |
| Admin | All permissions including audit logs, system health, settings, users, model management |

Server-side `require_permission(...)` dependencies are authoritative; frontend gating is convenience only.
