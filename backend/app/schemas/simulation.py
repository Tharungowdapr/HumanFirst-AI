"""Workforce simulation schemas."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.simulation import SimulationStatus


class SimulationConfig(BaseModel):
    """Configuration for starting a synthetic workforce simulation."""

    name: str = Field(default="Synthetic Shift Simulation", min_length=1, max_length=255)
    scenario_id: uuid.UUID | None = None
    worker_count: int = Field(default=10, ge=1, le=500)
    duration_minutes: int = Field(default=60, ge=1, le=1440)
    speed_multiplier: float = Field(default=1.0, ge=0.01, le=50.0)
    missing_data_rate: float = Field(default=0.0, ge=0.0, le=1.0)
    noise_level: float = Field(default=0.05, ge=0.0, le=1.0)
    departments: int = Field(default=2, ge=1, le=20)


class SimulationStartResponse(BaseModel):
    """Response returned when a simulation session is started."""

    model_config = ConfigDict(from_attributes=True)

    session_id: uuid.UUID
    name: str
    status: SimulationStatus
    worker_count: int
    started_at: datetime | None = None
    message: str = "Simulation started"


class SimulationStatusResponse(BaseModel):
    """Live status of a simulation session."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    name: str
    status: SimulationStatus
    worker_count: int
    speed_multiplier: float
    missing_data_rate: float
    noise_level: float
    events_generated: int
    started_at: datetime | None = None
    ended_at: datetime | None = None


class SimulationEventResponse(BaseModel):
    """Single synthetic telemetry/assessment event emitted by the simulator."""

    session_id: uuid.UUID
    worker_id: uuid.UUID
    event_type: str
    timestamp: datetime
    payload: dict[str, Any] = Field(default_factory=dict)
