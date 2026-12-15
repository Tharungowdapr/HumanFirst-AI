"""Non-clinical operational physical strain & wellbeing risk engine (heuristic-v1)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.ai.feature_pipeline import DataQuality
from app.models.assessment import RiskLevel

NON_CLINICAL_DISCLAIMER = (
    "Operational workload and ergonomic strain indicator only — "
    "not a clinical assessment or medical diagnosis."
)


@dataclass(slots=True)
class RiskThresholds:
    """Configurable thresholds for heuristic-v1 operational strain scoring."""

    heart_rate_elevated: float = 115.0
    heart_rate_high: float = 140.0
    motion_energy_high: float = 160.0
    sustained_high_activity_minutes: float = 20.0
    low_threshold: float = 30.0
    moderate_threshold: float = 55.0
    elevated_threshold: float = 75.0


@dataclass(slots=True)
class RiskResult:
    """Output of the non-clinical operational strain risk engine."""

    risk_score: float
    risk_level: RiskLevel
    reason_codes: list[str] = field(default_factory=list)
    triggered_rules: list[dict[str, Any]] = field(default_factory=list)
    model_version: str = "heuristic-v1"
    disclaimer: str = NON_CLINICAL_DISCLAIMER


class RiskEngine:
    """Heuristic-v1 operational strain and workload risk scorer."""

    HIGH_INTENSITY_ACTIVITIES = {"running", "rope_jumping", "ascending_stairs", "cycling"}
    MODERATE_ACTIVITIES = {"walking", "nordic_walking", "descending_stairs"}

    def __init__(self, thresholds: RiskThresholds | None = None) -> None:
        self.thresholds = thresholds or RiskThresholds()

    def evaluate(
        self,
        features: dict[str, float],
        activity_class: str,
        data_quality: DataQuality = DataQuality.GOOD,
        sustained_high_minutes: float = 0.0,
    ) -> RiskResult:
        """Compute an operational strain score (0-100) with explicit reason codes."""
        score = 10.0
        reason_codes: list[str] = []
        triggered_rules: list[dict[str, Any]] = []

        hr_mean = float(features.get("heart_rate__mean", 0.0))
        acc_energy = float(
            features.get("imu_hand_acc1_x__energy", 0.0)
            + features.get("imu_chest_acc1_x__energy", 0.0)
        )

        # Rule 1: Heart rate elevation (operational exertion proxy)
        if hr_mean >= self.thresholds.heart_rate_high:
            score += 38.0
            reason_codes.append("HIGH_EXERTION_HEART_RATE")
            triggered_rules.append({
                "rule": "HIGH_EXERTION_HEART_RATE",
                "metric": "heart_rate__mean",
                "value": round(hr_mean, 2),
                "threshold": self.thresholds.heart_rate_high,
                "points": 38.0,
            })
        elif hr_mean >= self.thresholds.heart_rate_elevated:
            score += 22.0
            reason_codes.append("ELEVATED_EXERTION_HEART_RATE")
            triggered_rules.append({
                "rule": "ELEVATED_EXERTION_HEART_RATE",
                "metric": "heart_rate__mean",
                "value": round(hr_mean, 2),
                "threshold": self.thresholds.heart_rate_elevated,
                "points": 22.0,
            })

        # Rule 2: Activity intensity
        if activity_class in self.HIGH_INTENSITY_ACTIVITIES:
            score += 24.0
            reason_codes.append("HIGH_INTENSITY_ACTIVITY")
            triggered_rules.append({
                "rule": "HIGH_INTENSITY_ACTIVITY",
                "metric": "activity_class",
                "value": activity_class,
                "threshold": sorted(self.HIGH_INTENSITY_ACTIVITIES),
                "points": 24.0,
            })
        elif activity_class in self.MODERATE_ACTIVITIES:
            score += 10.0
            reason_codes.append("MODERATE_ACTIVITY_LOAD")
            triggered_rules.append({
                "rule": "MODERATE_ACTIVITY_LOAD",
                "metric": "activity_class",
                "value": activity_class,
                "threshold": sorted(self.MODERATE_ACTIVITIES),
                "points": 10.0,
            })

        # Rule 3: Mechanical motion energy
        if acc_energy >= self.thresholds.motion_energy_high:
            score += 18.0
            reason_codes.append("HIGH_MOTION_ENERGY")
            triggered_rules.append({
                "rule": "HIGH_MOTION_ENERGY",
                "metric": "combined_acc_energy",
                "value": round(acc_energy, 2),
                "threshold": self.thresholds.motion_energy_high,
                "points": 18.0,
            })

        # Rule 4: Sustained exertion duration
        if sustained_high_minutes >= self.thresholds.sustained_high_activity_minutes:
            score += 15.0
            reason_codes.append("SUSTAINED_WORKLOAD_DURATION")
            triggered_rules.append({
                "rule": "SUSTAINED_WORKLOAD_DURATION",
                "metric": "sustained_high_minutes",
                "value": round(sustained_high_minutes, 1),
                "threshold": self.thresholds.sustained_high_activity_minutes,
                "points": 15.0,
            })

        # Rule 5: Telemetry quality notice
        if data_quality == DataQuality.MISSING:
            reason_codes.append("MISSING_TELEMETRY")
            score = min(score, 25.0)
            triggered_rules.append({
                "rule": "MISSING_TELEMETRY",
                "metric": "data_quality",
                "value": data_quality.value,
                "threshold": "good",
                "points": 0.0,
            })
        elif data_quality == DataQuality.DEGRADED:
            reason_codes.append("DEGRADED_TELEMETRY")
            triggered_rules.append({
                "rule": "DEGRADED_TELEMETRY",
                "metric": "data_quality",
                "value": data_quality.value,
                "threshold": "good",
                "points": 0.0,
            })

        bounded_score = round(max(0.0, min(100.0, score)), 2)
        risk_level = self._score_to_level(bounded_score)

        return RiskResult(
            risk_score=bounded_score,
            risk_level=risk_level,
            reason_codes=reason_codes,
            triggered_rules=triggered_rules,
            model_version="heuristic-v1",
            disclaimer=NON_CLINICAL_DISCLAIMER,
        )

    def _score_to_level(self, score: float) -> RiskLevel:
        if score >= self.thresholds.elevated_threshold:
            return RiskLevel.HIGH
        if score >= self.thresholds.moderate_threshold:
            return RiskLevel.ELEVATED
        if score >= self.thresholds.low_threshold:
            return RiskLevel.MODERATE
        return RiskLevel.LOW
