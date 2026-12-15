"""Abstract base adapter for external wearable and telemetry integrations."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.schemas.device import IntegrationResponse, IntegrationTestResult


class BaseIntegrationAdapter(ABC):
    """Contract for all telemetry/wearable integration adapters."""

    provider: str
    display_name: str
    requires_platform: str | None = None

    @abstractmethod
    def get_status(self) -> IntegrationResponse:
        """Return current configuration, readiness, and capability status."""

    @abstractmethod
    def test_connection(self) -> IntegrationTestResult:
        """Verify whether this integration can be used in the current environment."""

    @abstractmethod
    def normalize_payload(self, raw_payload: dict[str, Any]) -> list[dict[str, Any]]:
        """Normalize provider-specific telemetry into HumanFirst SensorReadingCreate dicts."""
