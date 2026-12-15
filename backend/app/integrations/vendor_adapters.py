"""Registry for wearable and telemetry integration adapters."""
from __future__ import annotations

from app.integrations.base import BaseIntegrationAdapter
from app.integrations.health_connect import HealthConnectAdapter
from app.integrations.healthkit import HealthKitAdapter
from app.integrations.simulator import SimulatorAdapter
from app.schemas.device import IntegrationResponse, IntegrationTestResult


class IntegrationRegistry:
    """Central registry of available telemetry integration adapters."""

    def __init__(self) -> None:
        self._adapters: dict[str, BaseIntegrationAdapter] = {}
        self.register(SimulatorAdapter())
        self.register(HealthConnectAdapter())
        self.register(HealthKitAdapter())

    def register(self, adapter: BaseIntegrationAdapter) -> None:
        """Register or replace an integration adapter by provider key."""
        self._adapters[adapter.provider] = adapter

    def get(self, provider: str) -> BaseIntegrationAdapter | None:
        """Return adapter for provider key, or None if not found."""
        return self._adapters.get(provider)

    def list_statuses(self) -> list[IntegrationResponse]:
        """Return status metadata for all registered integrations."""
        return [adapter.get_status() for adapter in self._adapters.values()]

    def test_adapter(self, provider: str) -> IntegrationTestResult:
        """Run connection/readiness test for a registered provider."""
        adapter = self._adapters.get(provider)
        if adapter is None:
            return IntegrationTestResult(
                provider=provider,
                success=False,
                status="not_found",
                message=f"Unknown integration provider: {provider}",
            )
        return adapter.test_connection()
