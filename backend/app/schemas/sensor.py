"""Sensor ingestion and activity classification schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.sensor import SensorSource


class SensorReadingCreate(BaseModel):
    """Single sensor reading payload."""

    worker_id: uuid.UUID
    device_id: uuid.UUID | None = None
    timestamp: datetime
    metric_type: str = Field(min_length=1, max_length=100)
    value: float
    unit: str | None = Field(default=None, max_length=50)
    quality_score: float | None = Field(default=None, ge=0.0, le=1.0)
    is_simulated: bool = False
    source: SensorSource = SensorSource.DEVICE
    session_id: uuid.UUID | None = None


class SensorReadingResponse(BaseModel):
    """Persisted sensor reading response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    device_id: uuid.UUID | None = None
    worker_id: uuid.UUID
    timestamp: datetime
    metric_type: str
    value: float
    unit: str | None = None
    quality_score: float | None = None
    is_simulated: bool
    source: SensorSource
    session_id: uuid.UUID | None = None


class BatchSensorIngestion(BaseModel):
    """Batch sensor ingestion request."""

    readings: list[SensorReadingCreate] = Field(min_length=1, max_length=5000)
    run_inference: bool = True


class ActivityResponse(BaseModel):
    """Activity classification segment response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    worker_id: uuid.UUID
    start_time: datetime
    end_time: datetime
    activity_class: str
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    model_version: str | None = None
    data_quality: str = "good"
    is_simulated: bool = False
    feature_window_id: str | None = None
