"""In-memory and disk-backed ML model registry."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(slots=True)
class RegisteredModel:
    """Metadata record for a registered model version."""

    name: str
    version: str
    artifact_path: str
    framework: str = "scikit-learn"
    is_active: bool = False
    metrics: dict[str, Any] = field(default_factory=dict)
    registered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class ModelRegistry:
    """Registry for tracking available and active ML model versions."""

    def __init__(self) -> None:
        self._models: dict[str, RegisteredModel] = {}

    def register(
        self,
        name: str,
        version: str,
        artifact_path: str,
        framework: str = "scikit-learn",
        metrics: dict[str, Any] | None = None,
        activate: bool = False,
    ) -> RegisteredModel:
        """Register a model version and optionally mark it active."""
        if activate:
            for existing in self._models.values():
                existing.is_active = False

        record = RegisteredModel(
            name=name,
            version=version,
            artifact_path=artifact_path,
            framework=framework,
            is_active=activate,
            metrics=dict(metrics or {}),
        )
        self._models[version] = record
        return record

    def get(self, version: str) -> RegisteredModel | None:
        """Fetch a registered model by version."""
        return self._models.get(version)

    def get_active(self) -> RegisteredModel | None:
        """Return the currently active model version, if any."""
        for model in self._models.values():
            if model.is_active:
                return model
        return None

    def set_active(self, version: str) -> RegisteredModel:
        """Activate a registered model version by version string."""
        if version not in self._models:
            raise KeyError(f"Model version '{version}' is not registered.")
        for m in self._models.values():
            m.is_active = False
        self._models[version].is_active = True
        return self._models[version]

    def list_models(self) -> list[RegisteredModel]:
        """List all registered models sorted newest first."""
        return sorted(self._models.values(), key=lambda m: m.registered_at, reverse=True)
