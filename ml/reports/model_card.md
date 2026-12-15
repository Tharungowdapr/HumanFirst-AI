# Model Card — HumanFirst AI Activity Recognition

## Model details

- **Model name:** `pamap2_activity_baseline`
- **Runtime version label:** `pamap2-rf-v1.0.0`
- **Architecture:** fitted `StandardScaler` + `RandomForestClassifier` (XGBoost option exists in config but was not the verified exported model)
- **Task:** 10-class human activity recognition
- **Input:** 73 features from 2-second windows (200 samples at 100 Hz, stride 100)
- **Output:** activity label and class probabilities
- **Status:** trained, evaluated and exported; export validation passed

## Intended use

- Classify simulated or compatible IMU/heart-rate windows in the HumanFirst AI demo.
- Feed the downstream explainable, non-clinical heuristic strain-risk engine.
- Demonstrate a reproducible training-to-runtime feature contract.

Out of scope:

- Clinical or medical diagnosis.
- Safety certification or injury prevention claims.
- Individual discipline, productivity scoring or covert surveillance.
- Unvalidated sensor placements, sampling rates, populations or industrial environments.

## Training and evaluation data

- **Dataset:** PAMAP2 Physical Activity Monitoring Dataset (UCI ML Repository #231).
- **Subjects:** 9 healthy adults; 2,872,533 raw rows → 1,528,829 clean rows.
- **Activities:** lying (1), sitting (2), standing (3), walking (4), running (5), cycling (6), nordic_walking (7), ascending_stairs (12), descending_stairs (13), rope_jumping (24).
- **Split:** subject-independent; train `[101,102,103,104,105,106,109]`, test `[107,108]`.
- **Windowing:** 15,207 windows; 11,360 train and 3,847 test; `min_valid_pct=0.80`, majority label threshold `0.70`.
- **Preprocessing:** activity filtering, short forward-fill and linear interpolation, zero-phase 10 Hz Butterworth low-pass filtering on IMU channels.

## Feature contract

10 channels:

```text
imu_hand_acc1_x, imu_hand_acc1_y, imu_hand_acc1_z,
imu_hand_gyro_x, imu_hand_gyro_y, imu_hand_gyro_z,
imu_chest_acc1_x, imu_chest_acc1_y, imu_chest_acc1_z,
heart_rate
```

Each channel contributes `mean`, `std`, `min`, `max`, `range`, `zero_crossing_rate`, and `energy` (70 features). Three hand-acceleration correlations complete the 73-feature vector. The order is fixed by `ml/data/processed/feature_names.json` and mirrored in `backend/app/ai/feature_pipeline.py`.

## Verified performance

| Metric | Value |
|---|---:|
| Accuracy | `0.8576` |
| Macro F1 | `0.8531` |
| Macro precision | `0.8741` |
| Macro recall | `0.8523` |
| Weighted F1 | `0.8566` |
| Local p95 inference latency | `129.473 ms` |

The p95 was measured on this workspace with 200 runs after 10 warmups. The config target was `<15 ms` and was not achieved; do not present this as an SLA.

Weakest classes were `standing` (F1 `0.6690`) and `descending_stairs` (F1 `0.6626`). See [`evaluation_summary.md`](evaluation_summary.md) and [`metrics.json`](metrics.json).

## Runtime artifact contract

The classifier is exported as a plain `RandomForestClassifier`, not a dictionary. Its companion files must be loaded together:

| File | Purpose |
|---|---|
| `activity_model.joblib` | classifier |
| `feature_pipeline.joblib` | fitted `StandardScaler` |
| `label_encoder.joblib` | class-index mapping |
| `model_metadata.json` | provenance, split, metrics, validation record |

The backend applies the scaler before prediction and computes SHAP explanations on the scaled matrix. This is covered by regression tests.

## Ethical considerations and limitations

1. PAMAP2 has 9 young, healthy subjects; generalization to diverse workers, PPE and industrial settings is unverified.
2. Sensor placement and sampling rate are part of the contract; missing or shifted sensors degrade quality.
3. Class imbalance affects minority classes despite `balanced_subsample`.
4. SHAP values show statistical association in feature space, not causal biomechanics.
5. Activity classification does not equal fatigue, strain or injury risk.
6. No real wearable or clinical workflow was validated.

## Recommendation

Use only as an explainable demonstration component. Any worker-facing deployment requires domain-specific data collection, independent validation, privacy review, and human oversight.
