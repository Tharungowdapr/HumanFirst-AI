"""Integration registry. Adapters are explicit; no arbitrary URLs are fetched."""
from __future__ import annotations

from typing import Any

from app.integrations.health_connect import HealthConnectAdapter
from app.integrations.healthkit import HealthKitAdapter
from app.integrations.simulator import SimulatorAdapter
from app.integrations.vendor_adapters import IntegrationRegistry

_registry = IntegrationRegistry()


def registry() -> list[dict[str, Any]]:
    return [status.model_dump() for status in _registry.list_statuses()]


def test_adapter(provider: str) -> dict[str, Any]:
    adapter = _registry.get(provider)
    if adapter is not None:
        return adapter.test_connection().model_dump()
    return {
        "provider": provider,
        "success": False,
        "status": "not_supported",
        "message": "Unknown provider. No connection attempt was made.",
        "details": {},
    }


def model_metadata() -> dict[str, Any]:
    from app.ai.model_loader import ModelLoader
    from app.core.config import get_settings
    from app.services.sensor_service import get_inference_service

    get_inference_service()
    metadata = dict(ModelLoader().get_model_metadata())
    metadata["model_version_configured"] = get_settings().MODEL_VERSION
    metadata.pop("model_path", None)
    return metadata
