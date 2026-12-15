# ML data directory

Raw and processed datasets are **excluded from version control** (`.gitignore`) because of size and reproducibility.

## Subdirectories

### `raw/`

Contains the downloaded UCI PAMAP2 archive and extracted `PAMAP2_Dataset/` files.

```bash
python src/download_data.py --output-dir data/raw
```

The downloader verifies SHA-256 `76b3580bd5a804121f507717cb498c66a312ef5c774f4a78ac470e6558add352`. The UCI archive contains a **nested `PAMAP2_Dataset.zip`**; it must be extracted before preprocessing. The provided download script handles this layout.

Validation:

```bash
python src/validate_data.py --data-dir data/raw --report-dir reports
```

### `processed/`

Contains cleaned per-subject Parquet files (`subject_101.parquet`, …), `pamap2_combined.parquet`, `features.parquet`, `feature_names.json`, `label_encoder.joblib`, `activity_mapping.json`, and `preprocess_config.json`.

```bash
python src/preprocess.py --data-dir data/raw --output-dir data/processed
python src/feature_engineering.py --input-file data/processed/pamap2_combined.parquet --output-dir data/processed
```

Verified preprocessing result: 2,872,533 raw rows → 1,528,829 clean rows across 9 subjects and 10 activities. Feature extraction produced 15,207 windows with 73 features.

## Dataset reference

- **Name:** PAMAP2 Physical Activity Monitoring Dataset, UCI ML Repository #231
- **Subjects:** 9 (`subject101.dat` – `subject109.dat`)
- **Sampling:** 100 Hz IMU; heart rate approximately 9 Hz, interpolated to the window pipeline
- **Raw schema:** 54 space-separated columns (timestamp, activity ID, heart rate, 3 × 17 IMU channels)
- **Supported activity IDs:** 1, 2, 3, 4, 5, 6, 7, 12, 13, 24

This is a public benchmark dataset, not industrial worker telemetry.
