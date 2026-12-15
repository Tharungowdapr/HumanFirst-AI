# ADR 0005 — Load and apply the fitted scaler at runtime

## Status

Accepted after defect fix, 2026-11-26.

## Context

`ml/src/train.py` fits a `StandardScaler` on training features and exports it as `feature_pipeline.joblib`. The initial runtime loader ignored it and passed raw features to the classifier. That created a training/inference mismatch and made SHAP explanations describe a different input space than the model actually needed.

## Decision

Treat four files as one artifact contract:

```text
activity_model.joblib       RandomForestClassifier
feature_pipeline.joblib     fitted StandardScaler
label_encoder.joblib        class-index mapping
feature_names.json          ordered 73-feature contract
```

`ModelLoader` loads all available parts. `InferenceService` applies the scaler before `predict_proba`. `ExplainabilityService` computes SHAP values on the scaled matrix while showing raw feature values to humans. Readiness metadata reports `scaler_loaded`.

## Consequences

Positive:

- Runtime predictions match the evaluated training pipeline.
- SHAP attributions correspond to the model's actual input.
- Regression tests lock the contract.

Negative:

- A partial artifact set can still start, but it may fall back or be inconsistent; deployment must copy all files together.

## Required practice

Regenerate and export all artifacts together after any training or feature-contract change.
