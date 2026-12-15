# ADR 0001 — Modular monolith for the MVP

## Status

Accepted, 2026-11-26.

## Context

The MVP must be runnable locally by another developer without infrastructure setup, while still demonstrating clear boundaries between API, services, AI, simulation, persistence and realtime delivery. The demo workflow needs a shared process for simulation tasks and WebSocket fan-out.

## Decision

Implement the backend as one FastAPI application with internal modules (`api`, `services`, `ai`, `simulation`, `models`, `schemas`, `core`, `ws`). Keep routers thin and put business logic in services. The frontend is a separate Next.js process; browser traffic uses relative `/api/v1` paths.

## Consequences

Positive:

- One command starts the API; SQLite works with no external database.
- In-process simulation tasks can use the same ingestion/inference code as API requests.
- Internal module boundaries remain explicit and testable.

Negative:

- No independent scaling of simulation, inference or WebSocket fan-out.
- Long-running simulation work competes with request handling in the same process.
- A production system would likely split these responsibilities.

## Alternatives considered

Separate worker service with Celery/Redis: rejected for the MVP because it adds setup complexity and was not needed to demonstrate the workflow. Celery is installed but no tasks are used.
