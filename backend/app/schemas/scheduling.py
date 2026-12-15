"""Scheduling, shift, and human-in-the-loop recommendation schemas."""
from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.assessment import RecommendationStatus, RecommendationType


class ShiftResponse(BaseModel):
    """Shift schedule response."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    dept_id: uuid.UUID | None = None
    name: str
    start_time: str
    end_time: str
    days_of_week: list[str] | list[int] | None = None
    is_active: bool


class RecommendationResponse(BaseModel):
    """AI-generated operational recommendation awaiting or after human review."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    worker_id: uuid.UUID
    assessment_id: uuid.UUID | None = None
    recommendation_type: RecommendationType
    title: str
    rationale: str
    priority: int
    status: RecommendationStatus
    reviewed_by: uuid.UUID | None = None
    reviewed_at: datetime | None = None
    review_note: str | None = None
    is_simulated: bool = False
    created_at: datetime


class RecommendationApprovalRequest(BaseModel):
    """Supervisor decision on a recommendation.

    The decision is encoded in the endpoint, so ``approved`` is optional. If a
    client supplies it, it must agree with the endpoint to avoid ambiguity.
    """

    approved: bool | None = None
    review_note: str | None = Field(default=None, max_length=1000)
