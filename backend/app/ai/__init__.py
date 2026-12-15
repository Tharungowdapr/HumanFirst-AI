"""AI module exports for HumanFirst AI."""
from app.ai.explainability import ExplainabilityService, ExplanationResult, FeatureContribution
from app.ai.feature_pipeline import (
    ACTIVITY_LABELS,
    ACC_CORR_PAIRS,
    MIN_VALID_PCT,
    SENSOR_CHANNELS,
    STRIDE,
    WINDOW_SIZE,
    DataQuality,
    FeatureExtractionResult,
    FeaturePipeline,
)
from app.ai.inference_service import ActivityPrediction, InferenceService
from app.ai.model_loader import ModelLoader
from app.ai.model_registry import ModelRegistry, RegisteredModel
from app.ai.risk_engine import NON_CLINICAL_DISCLAIMER, RiskEngine, RiskResult, RiskThresholds

__all__ = [
    "ACC_CORR_PAIRS",
    "ACTIVITY_LABELS",
    "ActivityPrediction",
    "DataQuality",
    "ExplainabilityService",
    "ExplanationResult",
    "FeatureContribution",
    "FeatureExtractionResult",
    "FeaturePipeline",
    "InferenceService",
    "MIN_VALID_PCT",
    "ModelLoader",
    "ModelRegistry",
    "NON_CLINICAL_DISCLAIMER",
    "RegisteredModel",
    "RiskEngine",
    "RiskResult",
    "RiskThresholds",
    "SENSOR_CHANNELS",
    "STRIDE",
    "WINDOW_SIZE",
]
