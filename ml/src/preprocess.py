"""
preprocess.py — HumanFirst AI / ML Pipeline
=============================================
Loads raw PAMAP2 .dat files, cleans and filters the data, applies a
Butterworth low-pass filter to IMU channels, normalises timestamps, and
saves per-subject and combined Parquet files.

Usage
-----
  python src/preprocess.py
  python src/preprocess.py --data-dir data/raw --output-dir data/processed

Pipeline Steps
--------------
1. Assign column names (54 cols per PAMAP2 schema)
2. Filter to supported activities only
3. Forward-fill missing values (≤ 2 s window), then linear interpolation, then drop
4. Normalise timestamps to relative seconds (0 = start of each subject's session)
5. Apply 4th-order Butterworth low-pass filter at 10 Hz to all IMU channels
6. Add subject_id column
7. Save per-subject Parquet + combined Parquet + preprocessing config JSON
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import butter, sosfiltfilt

# ---------------------------------------------------------------------------
# Constants / Configuration
# ---------------------------------------------------------------------------

PROTOCOL_SUBDIR = "PAMAP2_Dataset/Protocol"
NOMINAL_HZ = 100          # PAMAP2 sampling rate
FORWARD_FILL_SECS = 2     # max seconds to forward-fill NaN values
BUTTERWORTH_ORDER = 4
BUTTERWORTH_CUTOFF_HZ = 10.0

# Activities to keep (excludes 0=transient and rarely-labelled activities)
SUPPORTED_ACTIVITIES = [1, 2, 3, 4, 5, 6, 7, 12, 13, 24]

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

# IMU column suffix template (17 channels per sensor location)
_IMU_SUFFIX = [
    "temp",
    "acc1_x", "acc1_y", "acc1_z",
    "acc2_x", "acc2_y", "acc2_z",
    "gyro_x", "gyro_y", "gyro_z",
    "mag_x",  "mag_y",  "mag_z",
    "orient_w", "orient_x", "orient_y", "orient_z",
]

def _build_column_names() -> list[str]:
    names = ["timestamp", "activity_id", "heart_rate"]
    for loc in ("hand", "chest", "ankle"):
        for s in _IMU_SUFFIX:
            names.append(f"imu_{loc}_{s}")
    return names

COLUMN_NAMES = _build_column_names()

# IMU channels subject to Butterworth filter (exclude temp and orientation)
_IMU_MOTION_PATTERN = ["acc1", "acc2", "gyro", "mag"]
IMU_FILTER_COLS = [
    c for c in COLUMN_NAMES
    if any(pat in c for pat in _IMU_MOTION_PATTERN)
]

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
# Signal processing
# ---------------------------------------------------------------------------

def _butter_lowpass_filter(data: np.ndarray, cutoff: float, fs: float, order: int) -> np.ndarray:
    """Apply a zero-phase Butterworth low-pass filter."""
    nyq = 0.5 * fs
    normal_cutoff = cutoff / nyq
    sos = butter(order, normal_cutoff, btype="low", output="sos")
    return sosfiltfilt(sos, data)


def apply_lowpass(df: pd.DataFrame, fs: float = NOMINAL_HZ) -> pd.DataFrame:
    """Apply Butterworth LP filter to all IMU motion channels."""
    for col in IMU_FILTER_COLS:
        if col not in df.columns:
            continue
        series = df[col].values
        if np.isnan(series).any():
            # Fill NaN temporarily for filtering, re-apply mask after
            mask = np.isnan(series)
            filled = pd.Series(series).interpolate(limit_direction="both").values
            filtered = _butter_lowpass_filter(filled.astype(float), BUTTERWORTH_CUTOFF_HZ, fs, BUTTERWORTH_ORDER)
            filtered[mask] = np.nan
            df[col] = filtered
        else:
            df[col] = _butter_lowpass_filter(series.astype(float), BUTTERWORTH_CUTOFF_HZ, fs, BUTTERWORTH_ORDER)
    return df


# ---------------------------------------------------------------------------
# Per-subject processing
# ---------------------------------------------------------------------------

def load_subject(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=r"\s+", header=None)
    actual = df.shape[1]
    cols = COLUMN_NAMES[:actual]
    if actual > len(COLUMN_NAMES):
        for i in range(len(COLUMN_NAMES), actual):
            cols.append(f"extra_{i}")
    df.columns = cols
    subject_num = int("".join(filter(str.isdigit, path.stem)))
    df["subject_id"] = subject_num
    return df


def process_subject(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    sid = int(df["subject_id"].iloc[0])
    rows_before = len(df)

    # ── 1. Filter activities ─────────────────────────────────────────
    df = df[df["activity_id"].isin(SUPPORTED_ACTIVITIES)].copy()
    rows_after_activity = len(df)

    # ── 2. Normalise timestamp ───────────────────────────────────────
    df["timestamp"] = df["timestamp"] - df["timestamp"].iloc[0]

    # ── 3. Handle missing values ────────────────────────────────────
    # Forward-fill up to FORWARD_FILL_SECS * NOMINAL_HZ samples
    max_fill = int(FORWARD_FILL_SECS * NOMINAL_HZ)
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    df[numeric_cols] = df[numeric_cols].fillna(method="ffill", limit=max_fill)
    # Then linear interpolation
    df[numeric_cols] = df[numeric_cols].interpolate(method="linear", limit_direction="both")
    # Drop remaining NaN rows
    df.dropna(subset=numeric_cols, inplace=True)
    rows_after_nan = len(df)

    # ── 4. Butterworth low-pass filter ──────────────────────────────
    df = apply_lowpass(df)

    stats = {
        "subject_id": sid,
        "rows_raw": rows_before,
        "rows_after_activity_filter": rows_after_activity,
        "rows_after_nan_drop": rows_after_nan,
        "dropped_pct": round((1 - rows_after_nan / rows_before) * 100, 2) if rows_before else 0,
        "activity_distribution": {
            ACTIVITY_LABELS[int(k)]: int(v)
            for k, v in df["activity_id"].value_counts().items()
            if int(k) in ACTIVITY_LABELS
        },
    }

    log.info(
        "Subject %d: %d → %d rows (%.1f%% retained)",
        sid, rows_before, rows_after_nan,
        (rows_after_nan / rows_before * 100) if rows_before else 0,
    )
    return df, stats


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Preprocess PAMAP2 raw .dat files into clean Parquet datasets."
    )
    p.add_argument("--data-dir",    default="data/raw",       help="Raw data root dir")
    p.add_argument("--output-dir",  default="data/processed", help="Output Parquet dir")
    p.add_argument("--no-filter",   action="store_true",       help="Skip Butterworth filter")
    return p.parse_args()


def main() -> int:
    args = parse_args()

    protocol_dir = Path(args.data_dir) / PROTOCOL_SUBDIR
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not protocol_dir.exists():
        log.error(
            "Protocol directory not found: %s\nRun download_data.py first.",
            protocol_dir.resolve(),
        )
        return 1

    dat_files = sorted(protocol_dir.glob("*.dat"))
    if not dat_files:
        log.error("No .dat files found in %s", protocol_dir)
        return 1

    log.info("Processing %d subject files …", len(dat_files))
    all_frames: list[pd.DataFrame] = []
    all_stats: list[dict] = []

    for dat in dat_files:
        raw_df = load_subject(dat)
        processed_df, stats = process_subject(raw_df)
        all_stats.append(stats)
        all_frames.append(processed_df)

        subj_path = out_dir / f"subject_{stats['subject_id']:03d}.parquet"
        processed_df.to_parquet(subj_path, index=False)
        log.info("  Saved %s", subj_path.name)

    # ── Combined dataset ─────────────────────────────────────────────
    combined = pd.concat(all_frames, ignore_index=True)
    comb_path = out_dir / "pamap2_combined.parquet"
    combined.to_parquet(comb_path, index=False)
    log.info("Combined dataset saved: %s (%d rows)", comb_path.name, len(combined))

    # ── Preprocessing config ────────────────────────────────────────
    config = {
        "nominal_hz": NOMINAL_HZ,
        "supported_activities": SUPPORTED_ACTIVITIES,
        "activity_labels": ACTIVITY_LABELS,
        "forward_fill_secs": FORWARD_FILL_SECS,
        "butterworth_order": BUTTERWORTH_ORDER,
        "butterworth_cutoff_hz": BUTTERWORTH_CUTOFF_HZ,
        "imu_filter_columns": IMU_FILTER_COLS,
        "per_subject_stats": all_stats,
    }
    cfg_path = out_dir / "preprocess_config.json"
    cfg_path.write_text(json.dumps(config, indent=2))
    log.info("Preprocessing config saved: %s", cfg_path.name)

    # ── Global summary ───────────────────────────────────────────────
    total_raw = sum(s["rows_raw"] for s in all_stats)
    total_final = sum(s["rows_after_nan_drop"] for s in all_stats)
    log.info(
        "\n── Summary ─────────────────────────────────────────────\n"
        "  Subjects processed : %d\n"
        "  Total rows (raw)   : %d\n"
        "  Total rows (clean) : %d  (%.1f%% retained)\n"
        "  Activities kept    : %s",
        len(dat_files), total_raw, total_final,
        total_final / total_raw * 100 if total_raw else 0,
        [ACTIVITY_LABELS[a] for a in SUPPORTED_ACTIVITIES],
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
