#!/usr/bin/env python3
"""End-to-end API smoke test against a running HumanFirst AI backend.

Exercises the full simulated workflow:

    readiness -> login -> start simulation -> events -> alerts -> recommendations
    -> human approval -> audit trail -> stop -> confirmed reset

Every record produced by this script is labelled SIMULATED. It does not use or
create real worker data. Run the backend first, then:

    python scripts/smoke_api.py

Override the target with HF_API_URL, e.g. for Docker Compose use
``HF_API_URL=http://127.0.0.1:8000`` (the default).
"""
from __future__ import annotations

import os
import sys
import time

import httpx

BASE_URL = os.environ.get("HF_API_URL", "http://127.0.0.1:8000").rstrip("/")
EMAIL = os.environ.get("HF_SMOKE_EMAIL", "admin@humanfirst.example.com")
PASSWORD = os.environ.get("HF_SMOKE_PASSWORD", "DemoAdmin!2026")


def check(response: httpx.Response, expected: int = 200) -> dict:
    if response.status_code != expected:
        raise RuntimeError(
            f"Expected HTTP {expected}, got {response.status_code} for "
            f"{response.request.method} {response.request.url}: {response.text[:500]}"
        )
    if not response.content:
        return {}
    return response.json()


def main() -> int:
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        ready = check(client.get("/health/ready"))
        print(f"[ok] readiness: database={ready.get('database')}, "
              f"model_loaded={ready.get('model_loaded')}, "
              f"model_version={ready.get('model_version')}")

        login = check(client.post("/api/v1/auth/login", json={
            "email": EMAIL, "password": PASSWORD,
        }))
        client.headers["Authorization"] = f"Bearer {login['access_token']}"
        me = check(client.get("/api/v1/auth/me"))
        print(f"[ok] login: {me['email']} ({me['role']})")

        scenarios = check(client.get("/api/v1/simulation/scenarios"))["items"]
        keys = {item["key"] for item in scenarios}
        assert "no_break" in keys and "high_workload" in keys, keys
        print(f"[ok] scenarios available: {len(scenarios)}")

        config = {
            "name": "API Smoke Simulation",
            "worker_count": 6,
            "duration_minutes": 2,
            "speed_multiplier": 10.0,
            "missing_data_rate": 0.0,
            "noise_level": 0.08,
            "departments": 2,
        }
        response = client.post(
            "/api/v1/simulation/start",
            params={"scenario": "high_workload", "seed": 2026},
            json=config,
        )
        if response.status_code == 409 and "already active" in response.text:
            print("[info] clearing a pre-existing active simulation")
            sessions = check(client.get("/api/v1/simulation"))["items"]
            for session in sessions:
                if session.get("status") in {"running", "paused", "pending"}:
                    sid = session["id"]
                    check(client.post(f"/api/v1/simulation/{sid}/stop"))
                    check(client.post(f"/api/v1/simulation/{sid}/reset", params={"confirm": True}))
            response = client.post(
                "/api/v1/simulation/start",
                params={"scenario": "high_workload", "seed": 2026},
                json=config,
            )
        started = check(response)
        session_id = started["session_id"]
        print(f"[ok] simulation started: {session_id} (SIMULATED DATA)")

        deadline = time.monotonic() + 45
        status = check(client.get(f"/api/v1/simulation/{session_id}"))
        while status["events_generated"] == 0 and time.monotonic() < deadline:
            time.sleep(1)
            status = check(client.get(f"/api/v1/simulation/{session_id}"))
        if status["events_generated"] == 0:
            raise RuntimeError("Simulation generated no events within 45 seconds")
        print(f"[ok] events generated: {status['events_generated']}")

        events = check(client.get(f"/api/v1/simulation/{session_id}/events", params={"limit": 10}))
        assert events["items"], "No simulation events returned"
        simulated_flags = {
            event.get("payload", {}).get("is_simulated")
            for event in events["items"]
            if isinstance(event.get("payload"), dict)
        }
        print(f"[ok] recent events returned: {len(events['items'])}; "
              f"payload is_simulated flags={sorted(str(v) for v in simulated_flags)}")

        # Give the worker-level pipeline a moment to produce decisions.
        deadline = time.monotonic() + 30
        alerts = check(client.get("/api/v1/alerts", params={"page": 1, "page_size": 100}))
        recs = check(client.get("/api/v1/scheduling/recommendations", params={"page": 1, "page_size": 100}))
        while (alerts["total"] == 0 or recs["total"] == 0) and time.monotonic() < deadline:
            time.sleep(1)
            alerts = check(client.get("/api/v1/alerts", params={"page": 1, "page_size": 100}))
            recs = check(client.get("/api/v1/scheduling/recommendations", params={"page": 1, "page_size": 100}))
        print(f"[ok] alerts: total={alerts['total']}, open={alerts['open_count']}")
        print(f"[ok] recommendations: total={recs['total']}, pending={recs['pending_count']}")
        if alerts["total"] == 0:
            raise RuntimeError("Expected at least one simulated workload alert")
        if recs["pending_count"] == 0:
            raise RuntimeError("Expected at least one pending recommendation")

        pending = next(r for r in recs["items"] if r["status"] == "pending")
        approved = check(
            client.post(
                f"/api/v1/scheduling/recommendations/{pending['id']}/approve",
                json={"review_note": "Approved by API smoke test (human-in-the-loop demo)."},
            )
        )
        assert approved["status"] == "approved", approved
        print(f"[ok] human approval recorded for recommendation {pending['id']}")

        audit = check(client.get("/api/v1/admin/audit-logs", params={"limit": 100}))["items"]
        assert any(item["action"] == "recommendation.approved" for item in audit), audit[:3]
        print(f"[ok] audit trail contains recommendation.approved ({len(audit)} events)")

        stopped = check(client.post(f"/api/v1/simulation/{session_id}/stop"))
        assert stopped["status"] == "stopped", stopped
        reset = check(client.post(f"/api/v1/simulation/{session_id}/reset", params={"confirm": True}))
        assert reset["deleted"] is True, reset
        missing = client.get(f"/api/v1/simulation/{session_id}")
        assert missing.status_code == 404, missing.text
        print(f"[ok] simulation stopped and reset: {reset}")

        print("\nSMOKE TEST PASSED — all generated data was SIMULATED and heuristic-only.")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001 - CLI entry point reports all failures
        print(f"\nSMOKE TEST FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
