# ADR 0002 — Portable SQLAlchemy types and SQLite local default

## Status

Accepted, 2026-11-26.

## Context

The repository should run with zero database setup locally, but Docker Compose uses PostgreSQL. Database-specific column types would make local and Compose behavior diverge.

## Decision

Use SQLAlchemy portable `JSON` and `Uuid` types across ORM models. Default `DATABASE_URL` to `sqlite+aiosqlite:///./data/humanfirst.db`; Compose overrides it with PostgreSQL. Enable SQLite WAL mode and a 30-second busy timeout for local concurrency.

## Consequences

Positive:

- The same models work on SQLite and PostgreSQL.
- Local setup requires no database server.
- Simulation/API writes work without frequent lock failures.

Negative:

- Some PostgreSQL-specific features are not used.
- SQLite concurrency is still bounded; it is suitable for the demo, not production scale.

## Notes

Alembic has one initial migration. Startup bootstrap also creates missing tables and seeds demo identities.
