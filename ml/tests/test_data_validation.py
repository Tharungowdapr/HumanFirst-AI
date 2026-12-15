"""Unit tests for ml/src/validate_data.py."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ML_SRC = Path(__file__).resolve().parents[1] / "src"
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from validate_data import (  # noqa: E402
    COLUMN_NAMES,
    EXPECTED_COLS,
    check_activity_ids,
    check_columns,
    check_timestamps,
    missing_value_report,
    sampling_stats,
)


def _make_valid_df(n_rows: int = 50) -> pd.DataFrame:
    data = {col: np.zeros(n_rows, dtype=float) for col in COLUMN_NAMES}
    data["timestamp"] = np.arange(n_rows, dtype=float) * 0.01
    data["activity_id"] = np.ones(n_rows, dtype=int)
    data["subject_id"] = 101
    return pd.DataFrame(data)


def test_column_count_constant() -> None:
    assert len(COLUMN_NAMES) == EXPECTED_COLS == 54


def test_valid_dataframe_passes_all_checks() -> None:
    df = _make_valid_df()
    issues: list[str] = []
    check_columns(df, "subject101.dat", issues)
    check_activity_ids(df, "subject101.dat", issues)
    check_timestamps(df, "subject101.dat", issues)
    assert issues == []


def test_invalid_activity_and_non_monotonic_timestamp_flagged() -> None:
    df = _make_valid_df()
    df.loc[5, "activity_id"] = 999
    df.loc[10, "timestamp"] = -1.0

    issues: list[str] = []
    check_activity_ids(df, "subject101.dat", issues)
    check_timestamps(df, "subject101.dat", issues)

    assert len(issues) == 2
    assert any("unknown activity IDs" in msg for msg in issues)
    assert any("non-monotonic" in msg for msg in issues)


def test_missing_value_report_and_sampling_stats() -> None:
    df = _make_valid_df(100)
    df.loc[:9, "heart_rate"] = np.nan

    mvr = missing_value_report(df)
    assert mvr["heart_rate"] == 10.0

    stats = sampling_stats(df)
    assert stats["nominal_hz"] == 100.0
