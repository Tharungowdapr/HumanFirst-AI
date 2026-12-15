# HumanFirst AI — Machine Learning Pipeline (`ml/`)

This directory contains the end-to-end machine learning pipeline for **Human Activity Recognition (HAR)** using the **PAMAP2 Physical Activity Monitoring** dataset. The trained model powers real-time activity classification and downstream ergonomic/fatigue risk assessment in the HumanFirst AI backend.

---

## 📁 Directory Structure

```
ml/
├── README.md                          # This file
├── configs/
│   ├── activity_baseline.yaml         # Training, splitting, and model hyperparameters
│   └── evaluation.yaml                # Evaluation metrics, thresholds, and latency targets
├── data/
│   ├── README.md                      # Dataset provenance, schema, and download guide
│   ├── raw/                           # Raw PAMAP2 archive & .dat files (gitignored)
│   └── processed/                     # Cleaned Parquet files & extracted features (gitignored)
├── artifacts/
│   └── README.md                      # Model artifact contract & versioning notes
├── notebooks/
│   └── 01_dataset_exploration.ipynb   # Exploratory data analysis for PAMAP2
├── reports/
│   ├── metrics.json                   # Machine-readable evaluation metrics
│   ├── model_card.md                  # Model card (intended use, limitations, fairness)
│   └── evaluation_summary.md          # Human-readable evaluation & benchmark summary
├── src/
│   ├── download_data.py               # Download & verify PAMAP2 from UCI ML Repository
│   ├── validate_data.py               # Schema, timestamp, and missing-value validation
│   ├── preprocess.py                  # Activity filtering, imputation, 10 Hz Butterworth LP
│   ├── feature_engineering.py         # 2 s sliding-window (73 features) + label encoding
│   ├── train.py                       # Subject-independent train/test split & model training
│   ├── evaluate.py                    # Held-out subject evaluation, plots, and metrics.json
│   ├── explain.py                     # SHAP TreeExplainer global/local feature attribution
│   └── export_model.py                # Artifact integrity check & model_metadata.json export
└── tests/
    ├── __init__.py
    ├── test_data_validation.py        # Unit tests for raw data validation routines
    ├── test_feature_engineering.py    # Unit tests for 73-feature contract & windowing
    └── test_model_inference.py        # Unit tests for training/saving/loading/inference
```

---

## 🔄 End-to-End Workflow

Run all commands from the `ml/` directory (or adjust paths via CLI flags):

```bash
# 1. Download & extract PAMAP2 (~688 MB extracted)
python src/download_data.py --output-dir data/raw

# 2. Validate raw .dat files (54 columns, monotonic timestamps, activity IDs)
python src/validate_data.py --data-dir data/raw --report-dir reports

# 3. Preprocess signals (filter 10 activities, impute, 4th-order Butterworth @ 10 Hz)
python src/preprocess.py --data-dir data/raw --output-dir data/processed

# 4. Extract 2-second sliding-window features (200 samples @ 100 Hz, stride 100)
python src/feature_engineering.py --input-file data/processed/pamap2_combined.parquet --output-dir data/processed

# 5. Train baseline RandomForest (or pass --xgboost for XGBoost)
python src/train.py --config configs/activity_baseline.yaml

# 6. Evaluate on held-out test subjects
python src/evaluate.py --config configs/evaluation.yaml

# 7. Generate SHAP explainability plots & JSON summaries
python src/explain.py

# 8. Validate exported artifacts & update model_metadata.json
python src/export_model.py
```

The UCI archive contains a nested `PAMAP2_Dataset.zip`; `download_data.py` handles that layout and verifies SHA-256 `76b3580bd5a804121f507717cb498c66a312ef5c774f4a78ac470e6558add352`.

---

## 📜 Feature Contract (73 Features)

The feature names and computation order in [`src/feature_engineering.py`](src/feature_engineering.py) **must match** `backend/app/ai/feature_pipeline.py`:

- **10 Sensor Channels**: `imu_hand_acc1_x`, `imu_hand_acc1_y`, `imu_hand_acc1_z`, `imu_hand_gyro_x`, `imu_hand_gyro_y`, `imu_hand_gyro_z`, `imu_chest_acc1_x`, `imu_chest_acc1_y`, `imu_chest_acc1_z`, `heart_rate`
- **7 Per-Channel Statistics** (`70` features): `mean`, `std`, `min`, `max`, `range`, `zero_crossing_rate`, `energy` (named `<channel>__<stat>`)
- **3 Cross-Axis Correlations** (`3` features): `corr__imu_hand_acc1_x__imu_hand_acc1_y`, `corr__imu_hand_acc1_x__imu_hand_acc1_z`, `corr__imu_hand_acc1_y__imu_hand_acc1_z`
- **10 Supported Activities**: `lying` (1), `sitting` (2), `standing` (3), `walking` (4), `running` (5), `cycling` (6), `nordic_walking` (7), `ascending_stairs` (12), `descending_stairs` (13), `rope_jumping` (24)

Runtime inference applies the exported `StandardScaler` (`feature_pipeline.joblib`) before calling `activity_model.joblib`. SHAP explanations use the same scaled matrix. See [`artifacts/README.md`](artifacts/README.md) and ADR 0005 in `../docs/adr/0005-runtime-scaler-contract.md`.

---

## ✅ Verified Results

Subject-independent holdout (`test_subjects: [107, 108]`) produced accuracy `0.8576` and macro F1 `0.8531` on 3,847 test windows. The local p95 single-window latency was `129.473 ms`; the config target of `<15 ms` was not achieved and is not an SLA. Details are in [`reports/evaluation_summary.md`](reports/evaluation_summary.md).

---

## 🧪 Running ML Tests

```bash
cd ml
pytest tests/ -v
```

Coverage is measured with `python -m pytest -q --cov=src`; the verified package-wide statement coverage was 37.35% (CLI/data-prep scripts included). See [`../docs/verification-metrics.md`](../docs/verification-metrics.md) for the caveat and totals.
