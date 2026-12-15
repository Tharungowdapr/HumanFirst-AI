"""Transparent, human-supervised recommendation rules."""
from __future__ import annotations

import uuid
from typing import Any

from app.models.assessment import (
    AIAssessment,
    Recommendation,
    RecommendationStatus,
    RecommendationType,
    RiskLevel,
)
from app.models.alert import AlertSeverity
from app.ai.risk_engine import RiskResult


def severity_from_risk(level: RiskLevel) -> AlertSeverity:
    return {
        RiskLevel.LOW: AlertSeverity.INFO,
        RiskLevel.MODERATE: AlertSeverity.INFO,
        RiskLevel.ELEVATED: AlertSeverity.WARNING,
        RiskLevel.HIGH: AlertSeverity.HIGH,
    }[level]


def build_recommendations(
    *,
    worker_id: uuid.UUID,
    org_id: uuid.UUID,
    assessment: AIAssessment,
    risk: RiskResult,
    minutes_since_break: float | None,
    is_simulated: bool,
) -> list[Recommendation]:
    """Create at most three proposals; never reassign a worker automatically."""
    proposals: list[tuple[RecommendationType, str, str, int]] = []
    code_list = ", ".join(risk.reason_codes) or "baseline observation"

    if risk.risk_level in {RiskLevel.ELEVATED, RiskLevel.HIGH}:
        proposals.append(
            (
                RecommendationType.REST_BREAK,
                "Consider a short recovery break",
                f"Rule-based workload indicator ({risk.risk_score:.0f}/100) triggered by: {code_list}. "
                "This is an operational indicator, not a medical assessment. A supervisor should confirm.",
                1 if risk.risk_level == RiskLevel.HIGH else 2,
            )
        )
        proposals.append(
            (
                RecommendationType.TASK_ROTATION,
                "Propose rotation to a lower-demand task (requires approval)",
                "Sustained workload indicators suggest reviewing the current task assignment. "
                "No automatic reassignment is performed.",
                2,
            )
        )
    elif risk.risk_level == RiskLevel.MODERATE and (minutes_since_break is None or minutes_since_break >= 45):
        proposals.append(
            (
                RecommendationType.REST_BREAK,
                "Review break timing",
                f"Moderate workload indicator ({risk.risk_score:.0f}/100) with no recorded break "
                f"for {minutes_since_break if minutes_since_break is not None else 'an unknown duration'} minutes. "
                "Confirm with the worker before acting.",
                3,
            )
        )
    elif assessment.data_quality == "missing":
        proposals.append(
            (
                RecommendationType.WORKLOAD_REDUCTION,
                "Check device connection before interpreting workload",
                "Telemetry was missing. No confident risk assessment was produced; restore data before decisions.",
                2,
            )
        )
    elif assessment.data_quality == "degraded":
        proposals.append(
            (
                RecommendationType.HYDRATION_CHECK,
                "Ask the worker how they feel",
                "Telemetry quality was degraded. Confidence was capped; use worker feedback before acting.",
                3,
            )
        )

    return [
        Recommendation(
            org_id=org_id,
            worker_id=worker_id,
            assessment_id=assessment.id,
            recommendation_type=rec_type,
            title=title,
            rationale=rationale,
            priority=priority,
            status=RecommendationStatus.PENDING,
            is_simulated=is_simulated,
        )
        for rec_type, title, rationale, priority in proposals
    ]


async def decide_recommendation(
    *,
    recommendation: Recommendation,
    approved: bool,
    review_note: str | None,
    reviewer_id: uuid.UUID,
) -> dict[str, Any]:
    """Apply a human decision. Persisted by the caller."""
    from datetime import datetime, timezone

    recommendation.status = (
        RecommendationStatus.APPROVED if approved else RecommendationStatus.REJECTED
    )
    recommendation.reviewed_by = reviewer_id
    recommendation.reviewed_at = datetime.now(timezone.utc)
    recommendation.review_note = review_note
    return {
        "id": str(recommendation.id),
        "status": recommendation.status.value,
        "reviewed_at": recommendation.reviewed_at.isoformat(),
    }
