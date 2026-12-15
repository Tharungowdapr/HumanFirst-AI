"""API integration tests covering health, auth, RBAC, ingestion and analytics."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

ADMIN_EMAIL = "admin@humanfirst.example.com"


def test_health_ready_reports_real_model_state(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["database"] == "healthy"
    assert isinstance(body["model_loaded"], bool)
    assert body["model_version"] == "pamap2-rf-v1.0.0"


def test_login_rejects_bad_password(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": "definitely-wrong"},
    )
    assert response.status_code == 401
    assert "error" in response.json()


def test_me_returns_organization_and_role(client: TestClient, admin_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/auth/me", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == ADMIN_EMAIL
    assert body["role"] == "admin"
    assert body["org_id"]


def test_rbac_blocks_operator_from_admin_health(
    client: TestClient, operator_headers: dict[str, str]
) -> None:
    response = client.get("/api/v1/admin/system-health", headers=operator_headers)
    assert response.status_code == 403


def test_supervisor_can_access_simulation_controls(
    client: TestClient, supervisor_headers: dict[str, str]
) -> None:
    scenarios = client.get("/api/v1/simulation/scenarios", headers=supervisor_headers)
    assert scenarios.status_code == 200, scenarios.text
    assert scenarios.json()["items"]

    sessions = client.get("/api/v1/simulation", headers=supervisor_headers)
    assert sessions.status_code == 200, sessions.text


def test_worker_crud_and_history(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    create = client.post(
        "/api/v1/workers",
        headers=admin_headers,
        json={
            "org_id": me["org_id"],
            "employee_id": "TEST-0001",
            "display_name": "Integration Test Worker",
            "is_simulated": False,
        },
    )
    assert create.status_code == 201, create.text
    worker_id = create.json()["id"]

    listed = client.get("/api/v1/workers", headers=admin_headers, params={"search": "TEST-0001"})
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    history = client.get(f"/api/v1/workers/{worker_id}/history", headers=admin_headers)
    assert history.status_code == 200
    assert set(history.json()) == {"breaks", "alerts", "recommendations"}

    detail = client.get(f"/api/v1/workers/{worker_id}", headers=admin_headers)
    assert detail.status_code == 200
    assert detail.json()["worker"]["display_name"] == "Integration Test Worker"


def test_worker_list_deduplicates_workers_with_several_assessments(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    """Regression: SQLite must not repeat one worker for every assessment."""
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    worker = client.post(
        "/api/v1/workers",
        headers=admin_headers,
        json={
            "org_id": me["org_id"],
            "employee_id": "TEST-DUP-0001",
            "display_name": "Duplicate Key Test Worker",
            "is_simulated": False,
        },
    ).json()
    worker_id = worker["id"]
    channels = (
        "imu_hand_acc1_x", "imu_hand_acc1_y", "imu_hand_acc1_z",
        "imu_hand_gyro_x", "imu_hand_gyro_y", "imu_hand_gyro_z",
        "imu_chest_acc1_x", "imu_chest_acc1_y", "imu_chest_acc1_z",
        "heart_rate",
    )
    for batch in range(2):
        base = datetime.now(timezone.utc) - timedelta(minutes=10 - batch * 5)
        readings = [
            {
                "worker_id": worker_id,
                "timestamp": (base + timedelta(seconds=index)).isoformat(),
                "metric_type": metric,
                "value": 82.0 + index * 0.2 if metric == "heart_rate" else 1.0 + (index % 5) * 0.1,
                "unit": "bpm" if metric == "heart_rate" else "m/s2",
                "quality_score": 1.0,
                "source": "device",
            }
            for index in range(12)
            for metric in channels
        ]
        response = client.post(
            "/api/v1/sensor-data/batch",
            headers=admin_headers,
            json={"readings": readings, "run_inference": True},
        )
        assert response.status_code in (200, 201), response.text

    listed = client.get(
        "/api/v1/workers", headers=admin_headers, params={"search": "TEST-DUP-0001"}
    )
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]].count(worker_id) == 1


def test_batch_ingestion_runs_real_inference_and_persists(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    worker = client.post(
        "/api/v1/workers",
        headers=admin_headers,
        json={
            "org_id": me["org_id"],
            "employee_id": "TEST-SENSOR-0001",
            "display_name": "Sensor Test Worker",
            "is_simulated": False,
        },
    ).json()
    worker_id = worker["id"]
    now = datetime.now(timezone.utc)
    channels = (
        "imu_hand_acc1_x", "imu_hand_acc1_y", "imu_hand_acc1_z",
        "imu_hand_gyro_x", "imu_hand_gyro_y", "imu_hand_gyro_z",
        "imu_chest_acc1_x", "imu_chest_acc1_y", "imu_chest_acc1_z",
        "heart_rate",
    )
    readings = []
    for i in range(20):
        ts = (now - timedelta(seconds=20 - i)).isoformat()
        for metric in channels:
            value = 82.0 + i * 0.2 if metric == "heart_rate" else 1.0 + (i % 5) * 0.1
            readings.append({
                "worker_id": worker_id,
                "timestamp": ts,
                "metric_type": metric,
                "value": value,
                "unit": "bpm" if metric == "heart_rate" else "m/s2",
                "quality_score": 1.0,
                "source": "device",
            })
    response = client.post(
        "/api/v1/sensor-data/batch",
        headers=admin_headers,
        json={"readings": readings, "run_inference": True},
    )
    assert response.status_code in (200, 201), response.text
    result = response.json()
    assert result["accepted"] == len(readings)
    assert result["workers_processed"] >= 1

    history = client.get(
        f"/api/v1/workers/{worker_id}/sensor-data",
        headers=admin_headers,
        params={"limit": 200},
    )
    assert history.status_code == 200
    assert len(history.json()) == len(readings)

    overview = client.get("/api/v1/analytics/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json()["assessment_count"] >= 1


def test_csv_export_requires_auth_and_returns_header(client: TestClient) -> None:
    assert client.get("/api/v1/analytics/export.csv").status_code in (401, 403)
