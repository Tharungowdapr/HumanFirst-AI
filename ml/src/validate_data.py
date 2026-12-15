"""
validate_data.py — HumanFirst AI / ML Pipeline
================================================
Validates all PAMAP2 .dat files found in ml/data/raw/PAMAP2_Dataset/Protocol/.

Checks
------
* Number of columns (expected 54 — see note below)
* Valid activity IDs
* Timestamp monotonicity
* Missing-value rates
* Activity label distribution
* Sensor availability per subject
* Sampling statistics (mean / std inter-sample interval)

PAMAP2 Column Layout (54 columns)
----------------------------------
Index  Name                      Unit / Notes
-----  ------------------------  ----------------------------------
0      timestamp                 seconds
1      activity_id               int (see ACTIVITY_LABELS)
2      heart_rate                bpm (NaN if sensor missing)
3–18   imu_hand_*                16 columns (temp + acc1 + acc2 + gyro + mag + orient)
19–34  imu_chest_*               16 columns
35–50  imu_ankle_*               16 columns
(total: 3 + 3*16 = 51)   — NOTE: original files are space-separated with 54
                           tokens because acc has two ranges (acc1 & acc2)

IMU block column offsets (repeated for hand/chest/ankle):
  0: temperature (°C)
  1-3: accelerometer 1 (m/s²) x, y, z
  4-6: accelerometer 2 (m/s²) x, y, z
  7-9: gyroscope (rad/s) x, y, z
  10-12: magnetometer (µT) x, y, z
  13-16: orientation (quaternion w, x, y, z)

Activity IDs
------------
  0=transient, 1=lying, 2=sitting, 3=standing, 4=walking, 5=running,
  6=cycling, 7=nordic_walking, 9=watching_TV, 10=computer_work,
  11=car_driving, 12=ascending_stairs, 13=descending_stairs,
  16=vacuum_cleaning, 17=ironing, 18=folding_laundry,
  19=house_cleaning, 20=playing_soccer, 24=rope_jumping
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXPECTED_COLS = 54          # actual column count in raw PAMAP2 .dat files
PROTOCOL_SUBDIR = "PAMAP2_Dataset/Protocol"

ACTIVITY_LABELS: dict[int, str] = {
    0:  "transient",
    1:  "lying",
    2:  "sitting",
    3:  "standing",
    4:  "walking",
    5:  "running",
    6:  "cycling",
    7:  "nordic_walking",
    9:  "watching_TV",
    10: "computer_work",
    11: "car_driving",
    12: "ascending_stairs",
    13: "descending_stairs",
    16: "vacuum_cleaning",
    17: "ironing",
    18: "folding_laundry",
    19: "house_cleaning",
    20: "playing_soccer",
    24: "rope_jumping",
}

VALID_ACTIVITY_IDS = set(ACTIVITY_LABELS.keys())

# Build the full column name list
def _build_column_names() -> list[str]:
    names = ["timestamp", "activity_id", "heart_rate"]
    imu_suffix = [
        "temp",
        "acc1_x", "acc1_y", "acc1_z",
        "acc2_x", "acc2_y", "acc2_z",
        "gyro_x", "gyro_y", "gyro_z",
        "mag_x",  "mag_y",  "mag_z",
        "orient_w", "orient_x", "orient_y", "orient_z",
    ]
    for location in ("hand", "chest", "ankle"):
        for suffix in imu_suffix:
            names.append(f"imu_{location}_{suffix}")
    return names


COLUMN_NAMES = _build_column_names()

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
# Data loading
# ---------------------------------------------------------------------------

def load_dat_file(path: Path) -> pd.DataFrame:
    """Load a PAMAP2 .dat file into a DataFrame with named columns."""
    df = pd.read_csv(path, sep=r"\s+", header=None)
    actual = df.shape[1]
    if actual != EXPECTED_COLS:
        log.warning(
            "%s has %d columns (expected %d). Proceeding with available data.",
            path.name, actual, EXPECTED_COLS,
        )
    # Assign column names (truncate / pad as needed)
    cols = COLUMN_NAMES[:actual]
    if actual > len(COLUMN_NAMES):
        for i in range(len(COLUMN_NAMES), actual):
            cols.append(f"extra_{i}")
    df.columns = cols
    df["subject_id"] = int(path.stem.replace("subject", "").replace("S", ""))
    return df


# ---------------------------------------------------------------------------
# Validation routines
# ---------------------------------------------------------------------------

def check_columns(df: pd.DataFrame, fname: str, issues: list[str]) -> None:
    n = len([c for c in df.columns if c not in ("subject_id",)])
    if n != EXPECTED_COLS:
        issues.append(f"{fname}: column count {n} ≠ {EXPECTED_COLS}")


def check_activity_ids(df: pd.DataFrame, fname: str, issues: list[str]) -> None:
    unique = set(df["activity_id"].dropna().unique().astype(int))
    invalid = unique - VALID_ACTIVITY_IDS
    if invalid:
        issues.append(f"{fname}: unknown activity IDs {invalid}")


def check_timestamps(df: pd.DataFrame, fname: str, issues: list[str]) -> None:
    ts = df["timestamp"].dropna()
    if not ts.is_monotonic_increasing:
        n_violations = (ts.diff().dropna() < 0).sum()
        issues.append(
            f"{fname}: {n_violations} timestamp non-monotonic violations"
        )


def missing_value_report(df: pd.DataFrame) -> dict[str, float]:
    total = len(df)
    return {
        col: round(df[col].isna().sum() / total * 100, 2)
        for col in df.columns
        if col not in ("subject_id",)
    }


def sampling_stats(df: pd.DataFrame) -> dict[str, float]:
    dt = df["timestamp"].diff().dropna()
    dt_ms = dt * 1000  # convert seconds → ms
    return {
        "mean_interval_ms": round(dt_ms.mean(), 3),
        "std_interval_ms":  round(dt_ms.std(), 3),
        "min_interval_ms":  round(dt_ms.min(), 3),
        "max_interval_ms":  round(dt_ms.max(), 3),
        "nominal_hz":       round(1000 / dt_ms.mean(), 1) if dt_ms.mean() > 0 else None,
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Validate PAMAP2 dataset files and produce a validation report."
    )
    p.add_argument(
        "--data-dir",
        default="data/raw",
        help="Root directory containing PAMAP2_Dataset/ (default: data/raw)",
    )
    p.add_argument(
        "--report-dir",
        default="reports",
        help="Directory for the output JSON report (default: reports)",
    )
    p.add_argument(
        "--strict",
        action="store_true",
        help="Exit with error code if any validation issue is found.",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()

    protocol_dir = Path(args.data_dir) / PROTOCOL_SUBDIR
    report_dir = Path(args.report_dir)
    report_dir.mkdir(parents=True, exist_ok=True)

    if not protocol_dir.exists():
        log.error(
            "Protocol directory not found: %s\n"
            "Run  python src/download_data.py  first.",
            protocol_dir.resolve(),
        )
        return 1

    dat_files = sorted(protocol_dir.glob("*.dat"))
    if not dat_files:
        log.error("No .dat files found in %s", protocol_dir)
        return 1

    log.info("Found %d .dat files in %s", len(dat_files), protocol_dir)

    # ── Print data dictionary ──────────────────────────────────────────
    log.info("\n── Data Dictionary ───────────────────────────────────────")
    for i, name in enumerate(COLUMN_NAMES):
        print(f"  col {i:3d}: {name}")
    log.info("  col  54: subject_id  (added by pipeline)")

    all_issues: list[str] = []
    file_reports: list[dict] = []
    combined: list[pd.DataFrame] = []

    for dat in dat_files:
        log.info("Validating %s …", dat.name)
        df = load_dat_file(dat)
        combined.append(df)

        fname = dat.name
        check_columns(df, fname, all_issues)
        check_activity_ids(df, fname, all_issues)
        check_timestamps(df, fname, all_issues)

        activity_counts = (
            df["activity_id"]
            .value_counts()
            .rename(index=lambda x: ACTIVITY_LABELS.get(int(x), str(x)))
            .to_dict()
        )
        mvr = missing_value_report(df)
        ss = sampling_stats(df)

        file_reports.append({
            "file": fname,
            "rows": len(df),
            "subject_id": int(df["subject_id"].iloc[0]),
            "activity_distribution": {str(k): int(v) for k, v in activity_counts.items()},
            "missing_value_pct": mvr,
            "sampling_stats": ss,
        })

        log.info(
            "  rows=%d | activities=%s | sampling=%.1f Hz",
            len(df),
            list(activity_counts.keys())[:5],
            ss["nominal_hz"] or 0,
        )

    # ── Combined statistics ──────────────────────────────────────────
    all_df = pd.concat(combined, ignore_index=True)
    global_activity_dist = (
        all_df["activity_id"]
        .value_counts()
        .rename(index=lambda x: ACTIVITY_LABELS.get(int(x), str(x)))
        .to_dict()
    )

    # ── Build report ─────────────────────────────────────────────────
    report = {
        "dataset": "PAMAP2",
        "files_found": len(dat_files),
        "total_rows": len(all_df),
        "subjects": [r["subject_id"] for r in file_reports],
        "global_activity_distribution": {str(k): int(v) for k, v in global_activity_dist.items()},
        "issues": all_issues,
        "per_file": file_reports,
        "column_names": COLUMN_NAMES,
        "activity_labels": {str(k): v for k, v in ACTIVITY_LABELS.items()},
    }

    out_path = report_dir / "data_validation.json"
    out_path.write_text(json.dumps(report, indent=2))
    log.info("Validation report saved: %s", out_path)

    # ── Summary ──────────────────────────────────────────────────────
    if all_issues:
        log.warning("\n── Validation Issues ──────────────────────────────────")
        for iss in all_issues:
            log.warning("  ⚠  %s", iss)
    else:
        log.info("✓ No validation issues found.")

    log.info(
        "\nSummary: %d subjects | %d total rows | %d activities",
        len(dat_files),
        len(all_df),
        len(global_activity_dist),
    )

    if all_issues and args.strict:
        log.error("Exiting with error (--strict mode).")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
