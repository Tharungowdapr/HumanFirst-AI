"""Explainability service combining SHAP/feature attributions and rule triggers."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from app.ai.inference_service import ActivityPrediction
from app.ai.model_loader import ModelLoader
from app.ai.risk_engine import NON_CLINICAL_DISCLAIMER, RiskResult

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class FeatureContribution:
    """Single feature's contribution toward an activity or strain output."""

    feature_name: str
    value: float
    contribution: float


@dataclass(slots=True)
class ExplanationResult:
    """Human-readable explanation of activity classification and strain risk."""

    summary: str
    activity_class: str
    risk_score: float
    risk_level: str
    top_features: list[FeatureContribution] = field(default_factory=list)
    triggered_rules: list[dict[str, Any]] = field(default_factory=list)
    reason_codes: list[str] = field(default_factory=list)
    disclaimer: str = NON_CLINICAL_DISCLAIMER


class ExplainabilityService:
    """Generates SHAP-based (when available) + rule-based plain-English explanations."""

    def __init__(self, model_loader: ModelLoader | None = None) -> None:
        self.model_loader = model_loader or ModelLoader()

    def explain(
        self,
        prediction: ActivityPrediction,
        risk_result: RiskResult,
        top_k: int = 5,
    ) -> ExplanationResult:
        """Build a plain-English explanation with feature attributions and exact rule triggers."""
        features = prediction.feature_result.features if prediction.feature_result else {}
        top_features = self._compute_feature_contributions(features, top_k=top_k)

        rule_phrases: list[str] = []
        for rule in risk_result.triggered_rules:
            rule_name = rule.get("rule", "UNKNOWN")
            val = rule.get("value")
            thresh = rule.get("threshold")
            rule_phrases.append(f"{rule_name} (observed={val}, threshold={thresh})")

        if prediction.warning:
            quality_note = f" Note: {prediction.warning}"
        else:
            quality_note = ""

        if rule_phrases:
            rules_text = "; ".join(rule_phrases)
            summary = (
                f"Detected activity '{prediction.activity_class}' "
                f"(confidence {prediction.confidence:.0%}) with {risk_result.risk_level.value} "
                f"operational strain (score {risk_result.risk_score:.1f}/100). "
                f"Triggered factors: {rules_text}.{quality_note}"
            )
        else:
            summary = (
                f"Detected activity '{prediction.activity_class}' "
                f"(confidence {prediction.confidence:.0%}) with {risk_result.risk_level.value} "
                f"operational strain (score {risk_result.risk_score:.1f}/100). "
                f"No elevated strain thresholds were exceeded.{quality_note}"
            )

        return ExplanationResult(
            summary=summary,
            activity_class=prediction.activity_class,
            risk_score=risk_result.risk_score,
            risk_level=risk_result.risk_level.value,
            top_features=top_features,
            triggered_rules=list(risk_result.triggered_rules),
            reason_codes=list(risk_result.reason_codes),
            disclaimer=risk_result.disclaimer,
        )

    def _compute_feature_contributions(
        self,
        features: dict[str, float],
        top_k: int = 5,
    ) -> list[FeatureContribution]:
        """Use SHAP TreeExplainer when a tree model is loaded, else magnitude proxy."""
        if not features:
            return []

        model = self.model_loader.get_model()
        names = list(features.keys())
        raw_values = np.array([[features[n] for n in names]], dtype=float)
        model_values = raw_values
        scaler = self.model_loader.get_scaler()
        if scaler is not None and hasattr(scaler, "transform"):
            # SHAP must explain the same standardized matrix the model sees.
            model_values = scaler.transform(raw_values)

        if model is not None:
            try:
                import shap  # lazy import to avoid startup overhead if unused

                explainer = shap.TreeExplainer(model)
                shap_vals = explainer.shap_values(model_values)
                if isinstance(shap_vals, list):
                    # Multiclass: average absolute contribution across classes
                    contrib_vec = np.mean([np.abs(sv[0]) for sv in shap_vals], axis=0)
                elif getattr(shap_vals, "ndim", 0) == 3:
                    contrib_vec = np.mean(np.abs(shap_vals[0]), axis=1)
                else:
                    contrib_vec = np.abs(shap_vals[0])

                ranked = sorted(
                    zip(names, raw_values[0], contrib_vec),
                    key=lambda item: abs(float(item[2])),
                    reverse=True,
                )[:top_k]
                return [
                    FeatureContribution(
                        feature_name=n,
                        value=round(float(v), 4),
                        contribution=round(float(c), 4),
                    )
                    for n, v, c in ranked
                ]
            except Exception as exc:
                logger.debug("SHAP explanation unavailable (%s); using feature magnitude proxy.", exc)

        ranked_fallback = sorted(
            features.items(),
            key=lambda item: abs(float(item[1])),
            reverse=True,
        )[:top_k]
        return [
            FeatureContribution(
                feature_name=n,
                value=round(float(v), 4),
                contribution=round(abs(float(v)), 4),
            )
            for n, v in ranked_fallback
        ]
