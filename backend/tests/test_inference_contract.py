"""Regression tests for the training/runtime inference contract."""
from __future__ import annotations

import numpy as np

from app.ai.feature_pipeline import DataQuality, FeatureExtractionResult
from app.ai.inference_service import InferenceService


class RecordingModel:
    """Minimal classifier that records the matrix it was asked to score."""

    def __init__(self) -> None:
        self.classes_ = [1, 2]
        self.seen: np.ndarray | None = None

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        self.seen = np.array(X, copy=True)
        return np.array([[0.2, 0.8]])


class FakeScaler:
    """Stand-in for the StandardScaler exported by ml/src/train.py."""

    def transform(self, X: np.ndarray) -> np.ndarray:
        return np.asarray(X, dtype=float) * 10.0


class FakeEncoder:
    classes_ = [1, 2]


class FakeLoader:
    def __init__(self, model: RecordingModel, scaler: FakeScaler | None) -> None:
        self.model = model
        self.scaler = scaler

    def get_model(self) -> RecordingModel:
        return self.model

    def get_label_encoder(self) -> FakeEncoder:
        return FakeEncoder()

    def get_feature_names(self) -> list[str]:
        return ["feature_a", "feature_b"]

    def get_scaler(self) -> FakeScaler | None:
        return self.scaler

    def get_model_metadata(self) -> dict[str, object]:
        return {"loaded": True, "model_version": "contract-test"}


class FakePipeline:
    def extract_from_readings(self, readings: object) -> FeatureExtractionResult:
        return FeatureExtractionResult(
            features={"feature_a": 0.1, "feature_b": 0.2},
            feature_vector=np.array([0.1, 0.2]),
            feature_names=["feature_a", "feature_b"],
            data_quality=DataQuality.GOOD,
            completeness_ratio=1.0,
            sample_count=200,
        )


def test_inference_applies_exported_scaler_before_prediction() -> None:
    model = RecordingModel()
    service = InferenceService(model_loader=FakeLoader(model, FakeScaler()), feature_pipeline=FakePipeline())

    prediction = service.classify_activity([{}])

    assert prediction.activity_class == "sitting"
    assert model.seen is not None
    np.testing.assert_allclose(model.seen, [[1.0, 2.0]])


def test_inference_without_scaler_uses_raw_feature_order() -> None:
    model = RecordingModel()
    service = InferenceService(model_loader=FakeLoader(model, None), feature_pipeline=FakePipeline())

    service.classify_activity([{}])

    assert model.seen is not None
    np.testing.assert_allclose(model.seen, [[0.1, 0.2]])
