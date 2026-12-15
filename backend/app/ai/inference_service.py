"""Activity classification inference service."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from app.ai.feature_pipeline import (
    ACTIVITY_LABELS,
    DataQuality,
    FeatureExtractionResult,
    FeaturePipeline,
)
from app.ai.model_loader import ModelLoader

DEGRADED_CONFIDENCE_CAP = 0.45


@dataclass(slots=True)
class ActivityPrediction:
    """Result of activity classification for a sensor window."""

    activity_class: str
    confidence: float
    is_confident: bool
    data_quality: DataQuality
    model_version: str
    probabilities: dict[str, float] = field(default_factory=dict)
    feature_result: FeatureExtractionResult | None = None
    warning: str | None = None


class InferenceService:
    """Classifies worker physical activity while enforcing data-quality safety guards."""

    def __init__(
        self,
        model_loader: ModelLoader | None = None,
        feature_pipeline: FeaturePipeline | None = None,
        confidence_threshold: float = 0.60,
    ) -> None:
        self.model_loader = model_loader or ModelLoader()
        self.feature_pipeline = feature_pipeline or FeaturePipeline()
        self.confidence_threshold = confidence_threshold

    def classify_activity(
        self,
        window_data: pd.DataFrame | Sequence[Mapping[str, Any]],
    ) -> ActivityPrediction:
        """Classify activity from a window DataFrame or sequence of sensor readings.

        Never reports high confidence when telemetry is MISSING or DEGRADED.
        """
        if isinstance(window_data, pd.DataFrame):
            feat_res = self.feature_pipeline.extract_from_dataframe(window_data)
        else:
            feat_res = self.feature_pipeline.extract_from_readings(window_data)

        metadata = self.model_loader.get_model_metadata()
        model_version = str(metadata.get("model_version", "unloaded"))

        # Hard guard: never classify or claim confidence on missing data
        if feat_res.data_quality == DataQuality.MISSING:
            return ActivityPrediction(
                activity_class="unknown",
                confidence=0.0,
                is_confident=False,
                data_quality=DataQuality.MISSING,
                model_version=model_version,
                feature_result=feat_res,
                warning="Insufficient or missing sensor telemetry; classification withheld.",
            )

        model = self.model_loader.get_model()
        if model is None:
            return self._heuristic_fallback(feat_res, model_version="heuristic-fallback")

        X = feat_res.feature_vector.reshape(1, -1)
        expected_features = self.model_loader.get_feature_names()
        if expected_features and len(expected_features) == len(feat_res.feature_names):
            X = np.array([[feat_res.features.get(name, 0.0) for name in expected_features]], dtype=float)

        # Training fitted StandardScaler on the train split, so the classifier
        # expects standardized features. Applying it here keeps runtime
        # inference consistent with the exported evaluation metrics.
        scaler = self.model_loader.get_scaler()
        if scaler is not None and hasattr(scaler, "transform"):
            X = scaler.transform(X)

        probabilities: dict[str, float] = {}
        if hasattr(model, "predict_proba"):
            probs = model.predict_proba(X)[0]
            classes = self._resolve_classes(model, len(probs))
            probabilities = {cls: float(p) for cls, p in zip(classes, probs)}
            best_idx = int(np.argmax(probs))
            activity_class = classes[best_idx]
            raw_conf = float(probs[best_idx])
        else:
            raw_pred = model.predict(X)[0]
            activity_class = self._decode_label(raw_pred)
            raw_conf = 0.75

        if feat_res.data_quality == DataQuality.DEGRADED:
            capped_conf = round(min(raw_conf, DEGRADED_CONFIDENCE_CAP), 4)
            return ActivityPrediction(
                activity_class=activity_class,
                confidence=capped_conf,
                is_confident=False,
                data_quality=DataQuality.DEGRADED,
                model_version=model_version,
                probabilities=probabilities,
                feature_result=feat_res,
                warning="Degraded sensor telemetry; confidence capped and flagged uncertain.",
            )

        return ActivityPrediction(
            activity_class=activity_class,
            confidence=round(raw_conf, 4),
            is_confident=raw_conf >= self.confidence_threshold,
            data_quality=DataQuality.GOOD,
            model_version=model_version,
            probabilities=probabilities,
            feature_result=feat_res,
        )

    def _heuristic_fallback(
        self,
        feat_res: FeatureExtractionResult,
        model_version: str,
    ) -> ActivityPrediction:
        """Low-confidence kinematic fallback when no trained model artifact is loaded."""
        acc_energy = (
            feat_res.features.get("imu_hand_acc1_x__energy", 0.0)
            + feat_res.features.get("imu_chest_acc1_x__energy", 0.0)
        )
        hr_mean = feat_res.features.get("heart_rate__mean", 0.0)

        if acc_energy < 5.0 and hr_mean < 75.0:
            activity = "sitting"
        elif acc_energy < 40.0:
            activity = "standing"
        elif hr_mean >= 130.0 or acc_energy >= 180.0:
            activity = "running"
        else:
            activity = "walking"

        conf = 0.35 if feat_res.data_quality == DataQuality.DEGRADED else 0.50
        return ActivityPrediction(
            activity_class=activity,
            confidence=conf,
            is_confident=False,
            data_quality=feat_res.data_quality,
            model_version=model_version,
            feature_result=feat_res,
            warning="Trained model not loaded; using low-confidence heuristic fallback.",
        )

    def _resolve_classes(self, model: Any, n_classes: int) -> list[str]:
        encoder = self.model_loader.get_label_encoder()
        if encoder is not None and hasattr(encoder, "classes_"):
            return [self._decode_label(c) for c in encoder.classes_]
        if hasattr(model, "classes_"):
            return [self._decode_label(c) for c in model.classes_]
        return [f"class_{i}" for i in range(n_classes)]

    @staticmethod
    def _decode_label(raw: Any) -> str:
        if isinstance(raw, (int, np.integer)):
            return ACTIVITY_LABELS.get(int(raw), str(raw))
        return str(raw)
