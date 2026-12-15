"""Device and external integration schemas."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.device import ConnectionStatus


class DeviceCreate(BaseModel):
    """Payload to register a wearable or edge sensor device."""

    org_id: uuid.UUID
    worker_id: uuid.UUID | None = None
    device_type: str = Field(min_length=1, max_length=100)
    vendor: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    firmware_version: str | None = Field(default=None, max_length=50)
    is_simulated: bool = False
    metadata_json: dict[str, Any] | None = None


class DeviceResponse(BaseModel):
    """Registered device response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    worker_id: uuid.UUID | None = None
    device_type: str
    vendor: str | None = None
    model: str | None = None
    firmware_version: str | None = None
    connection_status: ConnectionStatus
    last_seen: datetime | None = None
    is_simulated: bool
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class IntegrationResponse(BaseModel):
    """Status and capability metadata for an integration adapter."""

    provider: str
    display_name: str
    status: str
    is_configured: bool
    is_enabled: bool = False
    requires_platform: str | None = None
    message: str | None = None
    capabilities: list[str] = Field(default_factory=list)


class IntegrationTestResult(BaseModel):
    """Result of testing connectivity/readiness of an integration adapter."""

    provider: str
    success: bool
    status: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
