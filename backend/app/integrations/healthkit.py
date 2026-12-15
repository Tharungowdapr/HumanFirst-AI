"""Apple HealthKit integration adapter (requires iOS client)."""
from __future__ import annotations

from typing import Any

from app.integrations.base import BaseIntegrationAdapter
from app.schemas.device import IntegrationResponse, IntegrationTestResult


class HealthKitAdapter(BaseIntegrationAdapter):
    """Adapter stub for Apple iOS HealthKit telemetry."""

    provider = "healthkit"
    display_name = "Apple HealthKit"
    requires_platform = "iOS"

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
                "Unconfigured: requires iOS/watchOS device with HealthKit entitlement "
                "and companion app authorization."
            ),
            capabilities=["heart_rate", "hrv", "workout_sessions"],
        )

    def test_connection(self) -> IntegrationTestResult:
        return IntegrationTestResult(
            provider=self.provider,
            success=False,
            status="unconfigured",
            message=(
                "HealthKit is unconfigured: requires an iOS/watchOS companion app "
                "with HealthKit authorization."
            ),
            details={"requires_platform": "iOS", "configured": self._is_configured},
        )

    def normalize_payload(self, raw_payload: dict[str, Any]) -> list[dict[str, Any]]:
        """Normalize HealthKit samples when pushed from an iOS companion."""
        if not self._is_configured:
            raise RuntimeError(
                "HealthKitAdapter is unconfigured and requires an iOS client."
            )
        return list(raw_payload.get("samples", []))
