"""Alert management schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.alert import AlertSeverity, AlertStatus


class AlertResponse(BaseModel):
    """Operational alert response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    worker_id: uuid.UUID
    assessment_id: uuid.UUID | None = None
    alert_type: str
    severity: AlertSeverity
    status: AlertStatus
    title: str
    message: str
    risk_score: float | None = None
    reason_codes: list[str] | None = None
    triggered_at: datetime
    resolved_at: datetime | None = None
    resolved_by: uuid.UUID | None = None
    resolution_note: str | None = None
    is_simulated: bool = False


class AlertAcknowledgeRequest(BaseModel):
    """Payload to acknowledge an open alert."""

    note: str | None = Field(default=None, max_length=1000)
    action_taken: str | None = Field(default=None, max_length=255)


class AlertResolveRequest(BaseModel):
    """Payload to resolve or dismiss an alert."""

    resolution_note: str | None = Field(default=None, max_length=1000)
    dismiss: bool = False


class AlertListResponse(BaseModel):
    """Paginated alert list."""

    items: list[AlertResponse]
    total: int = Field(ge=0)
    open_count: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
