# ADR 0003 — Keep browser access tokens in memory

## Status

Accepted for the MVP, 2026-11-26.

## Context

Browser storage such as `localStorage` is readable by any script on the origin. A demo platform should not normalize persistent token storage, but it also needs a simple login flow without building a full cookie/session subsystem.

## Decision

Store the access token and current user in an in-memory module in `frontend/src/lib/auth.ts`. Clear both on sign-out. Never write them to browser storage. The API client accepts an explicit token for the `/auth/me` bootstrap call immediately after login.

## Consequences

Positive:

- Tokens disappear on page reload and are not persisted to disk by the app.
- E2E tests can verify the in-memory-only behavior.

Negative:

- Reloading the page ends the session.
- There is no HttpOnly refresh-cookie rotation, replay protection or session revocation UI.

## Required before production

Implement HTTPS, HttpOnly refresh cookies with rotation, replay detection, and revocation. Update the frontend session flow accordingly.
