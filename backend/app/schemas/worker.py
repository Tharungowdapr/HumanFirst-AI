"""Worker profile schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WorkerCreate(BaseModel):
    """Payload for creating a worker profile."""

    org_id: uuid.UUID
    dept_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    employee_id: str | None = Field(default=None, max_length=100)
    display_name: str = Field(min_length=1, max_length=255)
    is_simulated: bool = False
    simulation_session_id: uuid.UUID | None = None
    activity_profile: str | None = Field(default=None, max_length=50)


class WorkerUpdate(BaseModel):
    """Payload for updating a worker profile."""

    dept_id: uuid.UUID | None = None
    employee_id: str | None = Field(default=None, max_length=100)
    display_name: str | None = Field(default=None, min_length=1, max_length=255)
    activity_profile: str | None = Field(default=None, max_length=50)


class WorkerResponse(BaseModel):
    """Detailed worker profile response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    dept_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None
    employee_id: str | None = None
    display_name: str
    is_simulated: bool
    simulation_session_id: uuid.UUID | None = None
    activity_profile: str | None = None
    created_at: datetime
    updated_at: datetime


class WorkerSummary(BaseModel):
    """Compact worker status summary for dashboards and lists."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    display_name: str
    employee_id: str | None = None
    dept_id: uuid.UUID | None = None
    is_simulated: bool = False
    current_activity: str | None = None
    latest_risk_score: float | None = Field(default=None, ge=0.0, le=100.0)
    latest_risk_level: str | None = None
    data_quality: str = "unknown"
    last_seen: datetime | None = None


class WorkerListResponse(BaseModel):
    """Paginated list of workers."""

    items: list[WorkerSummary]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
