"""Workforce analytics and data quality schemas."""
from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class OverviewResponse(BaseModel):
    """High-level organization wellbeing and operations overview."""

    total_workers: int = Field(ge=0)
    active_workers: int = Field(ge=0)
    simulated_workers: int = Field(ge=0)
    open_alerts: int = Field(ge=0)
    pending_recommendations: int = Field(ge=0)
    average_risk_score: float = Field(ge=0.0, le=100.0)
    high_risk_workers: int = Field(ge=0)
    data_quality_score: float = Field(ge=0.0, le=1.0)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ActivityDistributionResponse(BaseModel):
    """Breakdown of detected physical activity classes."""

    total_segments: int = Field(ge=0)
    distribution: dict[str, int] = Field(default_factory=dict)
    percentages: dict[str, float] = Field(default_factory=dict)
    window_start: datetime | None = None
    window_end: datetime | None = None


class DataQualityResponse(BaseModel):
    """Telemetry completeness and signal quality metrics."""

    overall_quality: str = "good"
    completeness_ratio: float = Field(ge=0.0, le=1.0)
    good_windows: int = Field(ge=0)
    degraded_windows: int = Field(ge=0)
    missing_windows: int = Field(ge=0)
    missing_channels: list[str] = Field(default_factory=list)


class WorkforceAnalyticsResponse(BaseModel):
    """Combined workforce analytics payload."""

    overview: OverviewResponse
    activity_distribution: ActivityDistributionResponse
    data_quality: DataQualityResponse
    risk_level_counts: dict[str, int] = Field(default_factory=dict)
