# Evaluation Summary — HumanFirst AI Activity Recognition

> **Current Status**: `evaluated` — results below were generated from the exported PAMAP2 model on held-out subjects. See [`metrics.json`](metrics.json) for the machine-readable report.

## Verified result

| Dimension | Value |
|---|---|
| Model | `RandomForestClassifier`, 200 trees, `balanced_subsample` |
| Features | 73 (10 channels × 7 statistics + 3 acceleration correlations) |
| Windows | 15,207 total; 11,360 train; 3,847 test |
| Split | Subject-independent; train `[101,102,103,104,105,106,109]`, test `[107,108]` |
| Accuracy | `0.8576` |
| Macro precision | `0.8741` |
| Macro recall | `0.8523` |
| Macro F1 | `0.8531` |
| Weighted F1 | `0.8566` |
| Mean inference latency | `111.184 ms` |
| p50 inference latency | `110.434 ms` |
| p95 inference latency | `129.473 ms` |
| Generated at | `2026-11-26T17:51:27.727999+00:00` |

The configuration's latency target was `target_p95_ms: 15.0`. The measured local p95 was `129.473 ms`, so **that target was not achieved**. Treat this as a local observation, not an SLA or production benchmark.

Acceptance thresholds were `accuracy >= 0.75` and `macro_f1 >= 0.70`; both were met on this holdout.

## Per-class F1

| Activity | F1 | Support |
|---|---:|---:|
| lying | 0.8000 | 496 |
| sitting | 0.9420 | 350 |
| standing | 0.6690 | 508 |
| walking | 0.9323 | 650 |
| running | 0.9351 | 200 |
| cycling | 0.9778 | 480 |
| nordic_walking | 0.8588 | 575 |
| ascending_stairs | 0.8870 | 292 |
| descending_stairs | 0.6626 | 209 |
| rope_jumping | 0.8662 | 87 |

`standing` and `descending_stairs` are the weakest classes. This is consistent with similar sensor signatures and class imbalance; it is not evidence of industrial robustness.

## Evaluation protocol

- **Split strategy:** subject-independent holdout to prevent window-level leakage.
- **Primary metric:** macro F1.
- **Secondary metrics:** accuracy, macro precision/recall, weighted F1, per-class metrics, confusion matrix.
- **Latency benchmark:** 10 warmup runs, 200 measured single-window runs.
- **Explainability:** SHAP `TreeExplainer` global summary and values.

## Generated artifacts

- `metrics.json` — machine-readable metrics, per-class results, confusion matrix, latency.
- `confusion_matrix.png` — annotated normalized confusion matrix.
- `classification_report.txt` — scikit-learn classification report.
- `feature_importance.json` / `feature_importance.png` — feature attribution summaries.
- `shap_values.json` / `shap_summary.png` — SHAP values and limitations metadata.

## Reproduce

From the `ml/` directory:

```bash
python src/download_data.py --output-dir data/raw
python src/validate_data.py --data-dir data/raw --report-dir reports
python src/preprocess.py --data-dir data/raw --output-dir data/processed
python src/feature_engineering.py --input-file data/processed/pamap2_combined.parquet --output-dir data/processed
python src/train.py --config configs/activity_baseline.yaml
python src/evaluate.py --config configs/evaluation.yaml
python src/explain.py
python src/export_model.py
```

The UCI PAMAP2 archive contains a nested `PAMAP2_Dataset.zip`; `download_data.py` handles extraction and verifies SHA-256 `76b3580bd5a804121f507717cb498c66a312ef5c774f4a78ac470e6558add352`.

## Interpretation boundary

These are benchmark results on a small public dataset with healthy subjects in controlled conditions. They are not clinical, occupational-safety, or industrial validation. The downstream strain risk score remains heuristic and non-clinical.
