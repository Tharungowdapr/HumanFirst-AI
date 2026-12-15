"""Unit tests for training, evaluation, and model inference pipeline."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ML_SRC = Path(__file__).resolve().parents[1] / "src"
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from evaluate import evaluate_model  # noqa: E402
from export_model import validate_and_export  # noqa: E402
from feature_engineering import ACC_CORR_PAIRS, SENSOR_CHANNELS  # noqa: E402
from train import subject_independent_split, train_pipeline  # noqa: E402


def _make_synthetic_features_df(n_per_subject: int = 30) -> tuple[pd.DataFrame, list[str]]:
    rng = np.random.default_rng(42)
    stats = ("mean", "std", "min", "max", "range", "zero_crossing_rate", "energy")
    feature_names = [f"{ch}__{s}" for ch in SENSOR_CHANNELS for s in stats]
    feature_names += [f"corr__{ca}__{cb}" for ca, cb in ACC_CORR_PAIRS]

    rows = []
    activities = [1, 2, 4]
    for sid in [101, 102, 107, 108]:
        for i in range(n_per_subject):
            act = activities[i % len(activities)]
            # Inject class-dependent signal so classifier learns cleanly
            feats = rng.normal(loc=float(act), scale=0.5, size=len(feature_names))
            row = dict(zip(feature_names, feats))
            row["activity_id"] = act
            row["subject_id"] = sid
            rows.append(row)

    return pd.DataFrame(rows), feature_names


def test_subject_independent_split_has_zero_overlap() -> None:
    df, _ = _make_synthetic_features_df()
    train_df, test_df, train_subs, test_subs = subject_independent_split(
        df, test_subjects=[107, 108]
    )
    assert set(train_subs).isdisjoint(set(test_subs))
    assert set(train_df["subject_id"].unique()).isdisjoint(
        set(test_df["subject_id"].unique())
    )
    assert test_subs == [107, 108]


def test_train_evaluate_export_end_to_end(tmp_path: Path) -> None:
    df, feature_names = _make_synthetic_features_df()
    features_path = tmp_path / "features.parquet"
    feature_names_path = tmp_path / "feature_names.json"
    artifacts_dir = tmp_path / "artifacts"
    reports_dir = tmp_path / "reports"

    df.to_parquet(features_path, index=False)
    feature_names_path.write_text(json.dumps(feature_names), encoding="utf-8")

    meta = train_pipeline(
        features_path=features_path,
        artifacts_dir=artifacts_dir,
        feature_names_path=feature_names_path,
        test_subjects=[107, 108],
        model_cfg={"random_forest": {"n_estimators": 20, "n_jobs": 1}},
    )
    assert meta["n_features"] == 73
    assert (artifacts_dir / "activity_model.joblib").exists()
    assert (artifacts_dir / "feature_pipeline.joblib").exists()
    assert (artifacts_dir / "label_encoder.joblib").exists()

    exported = validate_and_export(artifacts_dir)
    assert exported["export_validated"] is True
    assert exported["sanity_check"]["passed"] is True

    eval_result = evaluate_model(
        artifacts_dir=artifacts_dir,
        features_path=features_path,
        reports_dir=reports_dir,
        test_subjects=[107, 108],
        warmup_runs=2,
        benchmark_runs=10,
    )
    assert eval_result["status"] == "evaluated"
    assert eval_result["metrics"]["accuracy"] > 0.8
    assert (reports_dir / "metrics.json").exists()
    assert (reports_dir / "confusion_matrix.png").exists()
    assert (reports_dir / "classification_report.txt").exists()


def test_evaluate_missing_model_raises_clean_error(tmp_path: Path) -> None:
    import pytest

    with pytest.raises(FileNotFoundError, match="Missing required model artifacts"):
        evaluate_model(
            artifacts_dir=tmp_path / "missing_artifacts",
            features_path=tmp_path / "features.parquet",
            reports_dir=tmp_path / "reports",
        )
