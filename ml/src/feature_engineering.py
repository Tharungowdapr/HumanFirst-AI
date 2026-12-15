"""
feature_engineering.py — HumanFirst AI / ML Pipeline
======================================================
Sliding-window feature extraction over the preprocessed PAMAP2 dataset.

IMPORTANT — Feature Contract
-----------------------------
The feature names, computation order, and channel selection defined here
MUST exactly match what backend/app/ai/feature_pipeline.py uses for
real-time inference. Any change here requires a matching update there.

Feature Set
-----------
For each sensor channel in SENSOR_CHANNELS, the following statistics are
extracted per 2-second window (200 samples at 100 Hz):

  Per-channel (7 features each):
    mean, std, min, max, range, zero_crossing_rate, energy

  Accelerometer cross-axis correlations (hand IMU only, 3 pairs):
    corr_acc_xy, corr_acc_xz, corr_acc_yz

Window Parameters
-----------------
  window_size = 200 samples  (2 seconds @ 100 Hz)
  stride      = 100 samples  (1 second, 50% overlap)
  min_valid   = 0.80         (drop window if >20% NaN)
  min_majority = 0.70        (drop window if majority label <70%)

Usage
-----
  python src/feature_engineering.py
  python src/feature_engineering.py --input-file data/processed/pamap2_combined.parquet
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder

# ---------------------------------------------------------------------------
# Feature Contract — must match backend/app/ai/feature_pipeline.py
# ---------------------------------------------------------------------------

WINDOW_SIZE   = 200    # samples
STRIDE        = 100    # samples
MIN_VALID_PCT = 0.80   # fraction non-NaN required to keep window
MIN_MAJORITY  = 0.70   # majority-vote agreement threshold

# Sensor channels to extract features from (column names in processed data)
SENSOR_CHANNELS = [
    "imu_hand_acc1_x",  "imu_hand_acc1_y",  "imu_hand_acc1_z",
    "imu_hand_gyro_x",  "imu_hand_gyro_y",  "imu_hand_gyro_z",
    "imu_chest_acc1_x", "imu_chest_acc1_y", "imu_chest_acc1_z",
    "heart_rate",
]

# Accelerometer axes for cross-correlation (hand IMU)
ACC_CORR_PAIRS = [
    ("imu_hand_acc1_x", "imu_hand_acc1_y"),
    ("imu_hand_acc1_x", "imu_hand_acc1_z"),
    ("imu_hand_acc1_y", "imu_hand_acc1_z"),
]

ACTIVITY_LABELS: dict[int, str] = {
    1:  "lying",
    2:  "sitting",
    3:  "standing",
    4:  "walking",
    5:  "running",
    6:  "cycling",
    7:  "nordic_walking",
    12: "ascending_stairs",
    13: "descending_stairs",
    24: "rope_jumping",
}

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Feature computation helpers
# ---------------------------------------------------------------------------

def _zero_crossing_rate(x: np.ndarray) -> float:
    """Fraction of consecutive sign changes in the signal."""
    if len(x) < 2:
        return 0.0
    signs = np.sign(x - np.nanmean(x))
    return float(np.sum(np.abs(np.diff(signs)) > 0)) / (len(x) - 1)


def _energy(x: np.ndarray) -> float:
    """Mean squared value (energy proxy)."""
    return float(np.nansum(x ** 2) / len(x))


def compute_window_features(window: pd.DataFrame) -> dict[str, float] | None:
    """
    Compute statistical features for a single window DataFrame.
    Returns None if the window should be dropped (too many NaN).
    """
    features: dict[str, float] = {}

    # ── Per-channel statistics ───────────────────────────────────────
    for ch in SENSOR_CHANNELS:
        if ch not in window.columns:
            # Channel missing — fill with 0.0 (matches backend fallback)
            for stat in ("mean", "std", "min", "max", "range", "zero_crossing_rate", "energy"):
                features[f"{ch}__{stat}"] = 0.0
            continue

        vals = window[ch].values.astype(float)
        valid = vals[~np.isnan(vals)]
        n_valid = len(valid)

        if n_valid < int(WINDOW_SIZE * MIN_VALID_PCT):
            # This channel has too many NaN — use zeros rather than dropping
            # the whole window (channel-level tolerance)
            for stat in ("mean", "std", "min", "max", "range", "zero_crossing_rate", "energy"):
                features[f"{ch}__{stat}"] = 0.0
            continue

        features[f"{ch}__mean"]               = float(np.nanmean(vals))
        features[f"{ch}__std"]                = float(np.nanstd(vals))
        features[f"{ch}__min"]                = float(np.nanmin(vals))
        features[f"{ch}__max"]                = float(np.nanmax(vals))
        features[f"{ch}__range"]              = float(np.nanmax(vals) - np.nanmin(vals))
        features[f"{ch}__zero_crossing_rate"] = _zero_crossing_rate(valid)
        features[f"{ch}__energy"]             = _energy(valid)

    # ── Cross-axis correlations ──────────────────────────────────────
    for (ca, cb) in ACC_CORR_PAIRS:
        pair_name = f"corr__{ca}__{cb}"
        if ca in window.columns and cb in window.columns:
            va = window[ca].values.astype(float)
            vb = window[cb].values.astype(float)
            # Require both axes to have valid data
            mask = ~(np.isnan(va) | np.isnan(vb))
            if mask.sum() >= 2:
                corr = np.corrcoef(va[mask], vb[mask])[0, 1]
                features[pair_name] = float(corr) if np.isfinite(corr) else 0.0
            else:
                features[pair_name] = 0.0
        else:
            features[pair_name] = 0.0

    return features


def majority_vote(labels: np.ndarray) -> tuple[int, float]:
    """Return (most_common_label, fraction). """
    unique, counts = np.unique(labels, return_counts=True)
    idx = np.argmax(counts)
    return int(unique[idx]), float(counts[idx] / len(labels))


# ---------------------------------------------------------------------------
# Window segmentation
# ---------------------------------------------------------------------------

def extract_windows(
    df: pd.DataFrame,
    window_size: int = WINDOW_SIZE,
    stride: int = STRIDE,
    min_valid_pct: float = MIN_VALID_PCT,
    min_majority: float = MIN_MAJORITY,
) -> pd.DataFrame:
    """
    Segment *df* into overlapping windows and extract features.
    Groups by subject_id before windowing to avoid cross-subject leakage.
    """
    all_windows: list[dict] = []
    total_dropped_nan = 0
    total_dropped_majority = 0

    for sid, subj_df in df.groupby("subject_id"):
        subj_df = subj_df.reset_index(drop=True)
        n_rows = len(subj_df)

        for start in range(0, n_rows - window_size + 1, stride):
            end = start + window_size
            window = subj_df.iloc[start:end]

            # ── Window-level NaN check ───────────────────────────────
            # Check across all sensor channels collectively
            all_vals = window[
                [c for c in SENSOR_CHANNELS if c in window.columns]
            ].values
            valid_frac = np.sum(~np.isnan(all_vals)) / all_vals.size if all_vals.size else 0
            if valid_frac < min_valid_pct:
                total_dropped_nan += 1
                continue

            # ── Majority label ───────────────────────────────────────
            labels = window["activity_id"].values.astype(int)
            label, maj_frac = majority_vote(labels)
            if maj_frac < min_majority:
                total_dropped_majority += 1
                continue

            # ── Feature extraction ───────────────────────────────────
            feats = compute_window_features(window)
            if feats is None:
                total_dropped_nan += 1
                continue

            feats["activity_id"] = label
            feats["subject_id"]  = int(sid)
            all_windows.append(feats)

    log.info(
        "Windows dropped — NaN threshold: %d | Majority threshold: %d",
        total_dropped_nan, total_dropped_majority,
    )
    if not all_windows:
        return pd.DataFrame()
    return pd.DataFrame(all_windows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Extract sliding-window features from PAMAP2 processed data."
    )
    p.add_argument(
        "--input-file",
        default="data/processed/pamap2_combined.parquet",
        help="Path to combined processed Parquet file",
    )
    p.add_argument(
        "--output-dir",
        default="data/processed",
        help="Output directory for features and encoders",
    )
    p.add_argument("--window-size", type=int, default=WINDOW_SIZE)
    p.add_argument("--stride",      type=int, default=STRIDE)
    return p.parse_args()


def main() -> int:
    args = parse_args()

    input_path = Path(args.input_file)
    out_dir    = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not input_path.exists():
        log.error(
            "Input file not found: %s\nRun preprocess.py first.",
            input_path.resolve(),
        )
        return 1

    log.info("Loading %s …", input_path)
    df = pd.read_parquet(input_path)
    log.info("Loaded %d rows × %d cols", *df.shape)

    # ── Feature extraction ───────────────────────────────────────────
    log.info(
        "Extracting windows (size=%d, stride=%d) …",
        args.window_size, args.stride,
    )
    feat_df = extract_windows(df, args.window_size, args.stride)

    if feat_df.empty:
        log.error("No windows extracted. Check data or thresholds.")
        return 1

    # ── Encode labels ────────────────────────────────────────────────
    le = LabelEncoder()
    feat_df["label"] = le.fit_transform(feat_df["activity_id"])

    activity_mapping = {
        int(enc): ACTIVITY_LABELS.get(int(orig), str(orig))
        for enc, orig in zip(le.transform(le.classes_), le.classes_)
    }

    # ── Feature names (excludes label columns) ───────────────────────
    meta_cols   = {"activity_id", "subject_id", "label"}
    feature_names = [c for c in feat_df.columns if c not in meta_cols]

    # ── Save artifacts ───────────────────────────────────────────────
    feat_path = out_dir / "features.parquet"
    feat_df.to_parquet(feat_path, index=False)
    log.info("Features saved: %s (%d rows × %d features)", feat_path.name, len(feat_df), len(feature_names))

    fn_path = out_dir / "feature_names.json"
    fn_path.write_text(json.dumps(feature_names, indent=2))
    log.info("Feature names saved: %s", fn_path.name)

    le_path = out_dir / "label_encoder.joblib"
    joblib.dump(le, le_path)
    log.info("Label encoder saved: %s", le_path.name)

    am_path = out_dir / "activity_mapping.json"
    am_path.write_text(json.dumps(activity_mapping, indent=2))
    log.info("Activity mapping saved: %s", am_path.name)

    # ── Report ───────────────────────────────────────────────────────
    log.info("\n── Feature Engineering Report ───────────────────────────")
    log.info("  Total features : %d", len(feature_names))
    log.info("  Total windows  : %d", len(feat_df))

    log.info("\n  Windows per activity:")
    for act_id, name in ACTIVITY_LABELS.items():
        count = int((feat_df["activity_id"] == act_id).sum())
        if count > 0:
            log.info("    %-20s : %d", name, count)

    log.info("\n  Windows per subject:")
    for sid, grp in feat_df.groupby("subject_id"):
        log.info("    Subject %s : %d", sid, len(grp))

    return 0


if __name__ == "__main__":
    sys.exit(main())
