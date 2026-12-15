"""Google Health Connect integration adapter (requires Android client)."""
from __future__ import annotations

from typing import Any

from app.integrations.base import BaseIntegrationAdapter
from app.schemas.device import IntegrationResponse, IntegrationTestResult


class HealthConnectAdapter(BaseIntegrationAdapter):
    """Adapter stub for Android Health Connect SDK telemetry."""

    provider = "health_connect"
    display_name = "Google Health Connect"
    requires_platform = "Android"

    def __init__(self, is_configured: bool = False) -> None:
        self._is_configured = is_configured

    def get_status(self) -> IntegrationResponse:
        return IntegrationResponse(
            provider=self.provider,
            display_name=self.display_name,
            status="unconfigured" if not self._is_configured else "connected",
            is_configured=self._is_configured,
            is_enabled=False,
            requires_platform=self.requires_platform,
            message=(
                "Unconfigured: requires Android device with Health Connect permissions "
                "and mobile companion client."
            ),
            capabilities=["heart_rate", "steps", "active_calories"],
        )

    def test_connection(self) -> IntegrationTestResult:
        return IntegrationTestResult(
            provider=self.provider,
            success=False,
            status="unconfigured",
            message=(
                "Health Connect is unconfigured: requires an Android companion app "
                "to grant on-device Health Connect permissions and push records."
            ),
            details={"requires_platform": "Android", "configured": self._is_configured},
        )

    def normalize_payload(self, raw_payload: dict[str, Any]) -> list[dict[str, Any]]:
        """Normalize Health Connect records when pushed from an Android companion."""
        if not self._is_configured:
            raise RuntimeError(
                "HealthConnectAdapter is unconfigured and requires an Android client."
            )
        return list(raw_payload.get("records", []))
