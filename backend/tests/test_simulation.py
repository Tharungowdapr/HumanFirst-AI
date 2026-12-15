"""Simulation lifecycle and safety guard tests."""
from __future__ import annotations

from fastapi.testclient import TestClient

_CONFIG = {
    "name": "Lifecycle Test Shift",
    "worker_count": 2,
    "duration_minutes": 1,
    "speed_multiplier": 10.0,
    "missing_data_rate": 0.0,
    "noise_level": 0.05,
    "departments": 1,
}


def test_simulation_lifecycle_and_explicit_reset(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    scenarios = client.get("/api/v1/simulation/scenarios", headers=admin_headers)
    assert scenarios.status_code == 200
    assert any(s["key"] == "normal" for s in scenarios.json()["items"])

    started = client.post(
        "/api/v1/simulation/start",
        headers=admin_headers,
        json=_CONFIG,
        params={"scenario": "normal", "seed": 42},
    )
    assert started.status_code == 200, started.text
    session_id = started.json()["session_id"]

    # Reset must never happen without an explicit confirmation flag.
    unconfirmed = client.post(
        f"/api/v1/simulation/{session_id}/reset", headers=admin_headers
    )
    assert unconfirmed.status_code in (400, 409, 422)

    paused = client.post(f"/api/v1/simulation/{session_id}/pause", headers=admin_headers)
    assert paused.status_code == 200
    assert paused.json()["status"] == "paused"

    resumed = client.post(f"/api/v1/simulation/{session_id}/resume", headers=admin_headers)
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "running"

    stopped = client.post(f"/api/v1/simulation/{session_id}/stop", headers=admin_headers)
    assert stopped.status_code == 200
    assert stopped.json()["status"] == "stopped"

    events = client.get(f"/api/v1/simulation/{session_id}/events", headers=admin_headers)
    assert events.status_code == 200
    assert "items" in events.json()

    deleted = client.post(
        f"/api/v1/simulation/{session_id}/reset",
        headers=admin_headers,
        params={"confirm": True},
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    missing = client.get(f"/api/v1/simulation/{session_id}", headers=admin_headers)
    assert missing.status_code == 404


def test_simulation_bounds_are_server_enforced(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    invalid = dict(_CONFIG, worker_count=0)
    response = client.post("/api/v1/simulation/start", headers=admin_headers, json=invalid)
    assert response.status_code == 422
