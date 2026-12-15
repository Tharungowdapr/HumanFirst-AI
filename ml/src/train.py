"""
train.py — HumanFirst AI / ML Pipeline
======================================
Trains the baseline activity recognition model using a subject-independent
train/test split to prevent window-level temporal leakage.

Pipeline
--------
1. Load extracted window features (`features.parquet`) and feature contract
2. Split into train / test sets by `subject_id` (no subject overlap)
3. Fit `StandardScaler` on training features only
4. Train `RandomForestClassifier` (default) or `XGBClassifier` (`--xgboost`)
5. Save `activity_model.joblib`, `feature_pipeline.joblib`,
   `label_encoder.joblib`, and `model_metadata.json` to `artifacts/`

Usage
-----
  python src/train.py
  python src/train.py --config configs/activity_baseline.yaml
  python src/train.py --xgboost
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.preprocessing import LabelEncoder, StandardScaler

from feature_engineering import ACTIVITY_LABELS

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

META_COLS = {"activity_id", "subject_id", "label"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_config(config_path: Path | None) -> dict[str, Any]:
    """Load YAML configuration if present, returning an empty dict otherwise."""
    if config_path is None or not config_path.exists():
        if config_path is not None:
            log.warning("Config file not found (%s); using built-in defaults.", config_path)
        return {}
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def subject_independent_split(
    df: pd.DataFrame,
    test_subjects: list[int] | None = None,
    fallback_test_fraction: float = 0.25,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, list[int], list[int]]:
    """
    Split *df* into train and test DataFrames with zero subject overlap.

    Uses *test_subjects* when those subjects are present and leave at least one
    training subject; otherwise falls back to GroupShuffleSplit.
    """
    if "subject_id" not in df.columns:
        raise ValueError("Input DataFrame must contain a 'subject_id' column.")

    available_subjects = sorted(int(s) for s in df["subject_id"].unique())
    if len(available_subjects) < 2:
        raise ValueError(
            f"Subject-independent split requires at least 2 subjects, found {available_subjects}."
        )

    requested_test = [int(s) for s in (test_subjects or []) if int(s) in available_subjects]
    remaining_train = [s for s in available_subjects if s not in requested_test]

    if requested_test and remaining_train:
        train_df = df[df["subject_id"].isin(remaining_train)].reset_index(drop=True)
        test_df = df[df["subject_id"].isin(requested_test)].reset_index(drop=True)
        return train_df, test_df, remaining_train, requested_test

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=fallback_test_fraction,
        random_state=random_state,
    )
    train_idx, test_idx = next(splitter.split(df, groups=df["subject_id"]))
    train_df = df.iloc[train_idx].reset_index(drop=True)
    test_df = df.iloc[test_idx].reset_index(drop=True)
    train_subs = sorted(int(s) for s in train_df["subject_id"].unique())
    test_subs = sorted(int(s) for s in test_df["subject_id"].unique())
    return train_df, test_df, train_subs, test_subs


def build_model(
    use_xgboost: bool = False,
    model_cfg: dict[str, Any] | None = None,
    random_state: int = 42,
) -> tuple[Any, str, dict[str, Any]]:
    """Instantiate either RandomForestClassifier or XGBClassifier."""
    cfg = model_cfg or {}

    if use_xgboost:
        try:
            from xgboost import XGBClassifier
        except ImportError as exc:
            raise ImportError(
                "xgboost is required when --xgboost is specified. "
                "Install it with: pip install xgboost"
            ) from exc

        xgb_params = {
            "n_estimators": 200,
            "max_depth": 6,
            "learning_rate": 0.1,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "eval_metric": "mlogloss",
            "n_jobs": -1,
            "random_state": random_state,
        }
        xgb_params.update(cfg.get("xgboost", {}))
        return XGBClassifier(**xgb_params), "xgboost", xgb_params

    rf_params = {
        "n_estimators": 200,
        "max_depth": 20,
        "min_samples_split": 5,
        "min_samples_leaf": 2,
        "class_weight": "balanced_subsample",
        "n_jobs": -1,
        "random_state": random_state,
    }
    rf_params.update(cfg.get("random_forest", {}))
    return RandomForestClassifier(**rf_params), "random_forest", rf_params


def resolve_feature_names(df: pd.DataFrame, feature_names_path: Path | None) -> list[str]:
    """Load feature_names.json if available, else infer from DataFrame columns."""
    if feature_names_path and feature_names_path.exists():
        names = json.loads(feature_names_path.read_text(encoding="utf-8"))
        missing = [c for c in names if c not in df.columns]
        if missing:
            raise ValueError(f"Features from {feature_names_path} missing in DataFrame: {missing[:5]}")
        return list(names)
    return [c for c in df.columns if c not in META_COLS]


def train_pipeline(
    features_path: Path,
    artifacts_dir: Path,
    feature_names_path: Path | None = None,
    label_encoder_path: Path | None = None,
    test_subjects: list[int] | None = None,
    fallback_test_fraction: float = 0.25,
    use_xgboost: bool = False,
    model_cfg: dict[str, Any] | None = None,
    random_state: int = 42,
) -> dict[str, Any]:
    """Run the full training pipeline and persist artifacts. Returns metadata dict."""
    if not features_path.exists():
        raise FileNotFoundError(
            f"Features file not found: {features_path}\nRun feature_engineering.py first."
        )

    log.info("Loading features from %s …", features_path)
    df = pd.read_parquet(features_path)
    feature_names = resolve_feature_names(df, feature_names_path)

    # Encode labels consistently
    if label_encoder_path and label_encoder_path.exists():
        le: LabelEncoder = joblib.load(label_encoder_path)
    else:
        le = LabelEncoder()
        le.fit(df["activity_id"].astype(int))

    # Subject-independent split
    train_df, test_df, train_subs, test_subs = subject_independent_split(
        df,
        test_subjects=test_subjects,
        fallback_test_fraction=fallback_test_fraction,
        random_state=random_state,
    )
    log.info(
        "Subject-independent split — Train subjects: %s (%d windows) | Test subjects: %s (%d windows)",
        train_subs, len(train_df), test_subs, len(test_df),
    )

    X_train = train_df[feature_names].values.astype(np.float64)
    y_train = le.transform(train_df["activity_id"].astype(int))
    X_test = test_df[feature_names].values.astype(np.float64)
    y_test = le.transform(test_df["activity_id"].astype(int))

    # Fit scaler on training split only
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Build and train classifier
    model, model_type, hyperparams = build_model(
        use_xgboost=use_xgboost,
        model_cfg=model_cfg,
        random_state=random_state,
    )
    log.info("Training %s on %d samples × %d features …", model_type, *X_train_scaled.shape)
    model.fit(X_train_scaled, y_train)

    # Quick holdout check
    y_pred = model.predict(X_test_scaled)
    holdout_acc = float(accuracy_score(y_test, y_pred))
    holdout_f1 = float(f1_score(y_test, y_pred, average="macro", zero_division=0))
    log.info("Holdout validation — Accuracy: %.4f | Macro F1: %.4f", holdout_acc, holdout_f1)

    # Persist artifacts
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    model_path = artifacts_dir / "activity_model.joblib"
    pipeline_path = artifacts_dir / "feature_pipeline.joblib"
    le_out_path = artifacts_dir / "label_encoder.joblib"
    meta_path = artifacts_dir / "model_metadata.json"

    joblib.dump(model, model_path)
    joblib.dump(scaler, pipeline_path)
    joblib.dump(le, le_out_path)

    activity_mapping = {
        str(int(enc)): ACTIVITY_LABELS.get(int(orig), str(orig))
        for enc, orig in zip(le.transform(le.classes_), le.classes_)
    }

    metadata = {
        "model_type": model_type,
        "model_class": type(model).__name__,
        "n_features": len(feature_names),
        "feature_names": feature_names,
        "n_classes": len(le.classes_),
        "classes": [int(c) for c in le.classes_],
        "activity_mapping": activity_mapping,
        "split_strategy": "subject_independent",
        "train_subjects": train_subs,
        "test_subjects": test_subs,
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "hyperparameters": hyperparams,
        "holdout_metrics": {
            "accuracy": round(holdout_acc, 4),
            "macro_f1": round(holdout_f1, 4),
        },
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    meta_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    log.info("Artifacts saved to %s", artifacts_dir.resolve())
    return metadata


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train HumanFirst AI activity recognition model.")
    p.add_argument("--config", default="configs/activity_baseline.yaml", help="Path to YAML config")
    p.add_argument("--features-path", default=None, help="Override features.parquet path")
    p.add_argument("--artifacts-dir", default=None, help="Override artifacts output directory")
    p.add_argument("--test-subjects", type=int, nargs="+", default=None, help="Subject IDs for test holdout")
    p.add_argument("--xgboost", action="store_true", help="Train XGBClassifier instead of RandomForest")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(Path(args.config) if args.config else None)

    data_cfg = cfg.get("data", {})
    split_cfg = cfg.get("split", {})
    art_cfg = cfg.get("artifacts", {})
    exp_cfg = cfg.get("experiment", {})

    features_path = Path(args.features_path or data_cfg.get("features_path", "data/processed/features.parquet"))
    feature_names_path = Path(data_cfg.get("feature_names_path", "data/processed/feature_names.json"))
    label_encoder_path = Path(data_cfg.get("label_encoder_path", "data/processed/label_encoder.joblib"))
    artifacts_dir = Path(args.artifacts_dir or art_cfg.get("output_dir", "artifacts"))
    test_subjects = args.test_subjects or split_cfg.get("test_subjects", [107, 108])
    fallback_frac = float(split_cfg.get("fallback_test_fraction", 0.25))
    random_state = int(exp_cfg.get("random_state", 42))

    use_xgb = args.xgboost or (cfg.get("model", {}).get("type") == "xgboost")

    try:
        train_pipeline(
            features_path=features_path,
            artifacts_dir=artifacts_dir,
            feature_names_path=feature_names_path,
            label_encoder_path=label_encoder_path,
            test_subjects=test_subjects,
            fallback_test_fraction=fallback_frac,
            use_xgboost=use_xgb,
            model_cfg=cfg.get("model", {}),
            random_state=random_state,
        )
    except (FileNotFoundError, ImportError, ValueError) as exc:
        log.error("%s", exc)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
