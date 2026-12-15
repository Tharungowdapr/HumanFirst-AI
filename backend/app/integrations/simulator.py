"""Built-in synthetic workforce simulator integration adapter."""
from __future__ import annotations

from typing import Any

from app.integrations.base import BaseIntegrationAdapter
from app.schemas.device import IntegrationResponse, IntegrationTestResult


class SimulatorAdapter(BaseIntegrationAdapter):
    """Always-available synthetic telemetry adapter for demo and testing."""

    provider = "simulator"
    display_name = "HumanFirst Synthetic Workforce Simulator"
    requires_platform = None

    def get_status(self) -> IntegrationResponse:
        return IntegrationResponse(
            provider=self.provider,
            display_name=self.display_name,
            status="connected",
            is_configured=True,
            is_enabled=True,
            requires_platform=None,
            message="Built-in synthetic telemetry generator is ready.",
            capabilities=[
                "imu_hand_acc1",
                "imu_hand_gyro",
                "imu_chest_acc1",
                "heart_rate",
                "missing_data_injection",
                "noise_injection",
            ],
        )

    def test_connection(self) -> IntegrationTestResult:
        return IntegrationTestResult(
            provider=self.provider,
            success=True,
            status="connected",
            message="Synthetic simulator adapter is operational.",
            details={"mode": "in_process"},
        )

    def normalize_payload(self, raw_payload: dict[str, Any]) -> list[dict[str, Any]]:
        """Pass through already-normalized synthetic readings."""
        readings = raw_payload.get("readings", [])
        return [dict(r, is_simulated=True, source="simulator") for r in readings]
