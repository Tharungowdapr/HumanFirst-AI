"""Shared test fixtures. Tests always use an isolated temporary SQLite database."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

_TEST_DB = Path(__file__).resolve().parents[1] / "data" / "test_humanfirst.db"
_TEST_DB.parent.mkdir(parents=True, exist_ok=True)

# Set before importing the app: settings are resolved once via lru_cache.
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB.as_posix()}"
os.environ["ENVIRONMENT"] = "test"
os.environ["SEED_DEMO_ON_STARTUP"] = "true"
os.environ["AUTH_SECRET_KEY"] = "test-only-secret-key-not-for-production-use-1234567890"
os.environ["MODEL_PATH"] = str(
    Path(__file__).resolve().parents[2] / "ml" / "artifacts" / "activity_model.joblib"
)

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

ADMIN_EMAIL = "admin@humanfirst.example.com"
ADMIN_PASSWORD = "DemoAdmin!2026"
OPERATOR_EMAIL = "operator@humanfirst.example.com"
OPERATOR_PASSWORD = "DemoOperator!2026"
SUPERVISOR_EMAIL = "supervisor@humanfirst.example.com"
SUPERVISOR_PASSWORD = "DemoSupervisor!2026"


@pytest.fixture(scope="session")
def client() -> TestClient:
    _TEST_DB.unlink(missing_ok=True)
    with TestClient(app) as test_client:
        yield test_client
    _TEST_DB.unlink(missing_ok=True)


@pytest.fixture(scope="session")
def admin_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def supervisor_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": SUPERVISOR_EMAIL, "password": SUPERVISOR_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(scope="session")
def operator_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": OPERATOR_EMAIL, "password": OPERATOR_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
