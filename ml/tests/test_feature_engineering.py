"""Unit tests for ml/src/feature_engineering.py."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ML_SRC = Path(__file__).resolve().parents[1] / "src"
if str(ML_SRC) not in sys.path:
    sys.path.insert(0, str(ML_SRC))

from feature_engineering import (  # noqa: E402
    ACC_CORR_PAIRS,
    ACTIVITY_LABELS,
    SENSOR_CHANNELS,
    WINDOW_SIZE,
    compute_window_features,
    extract_windows,
    majority_vote,
)


def _make_synthetic_window(n_rows: int = WINDOW_SIZE, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    data = {ch: rng.normal(0.0, 1.0, size=n_rows) for ch in SENSOR_CHANNELS}
    data["heart_rate"] = rng.normal(85.0, 2.0, size=n_rows)
    return pd.DataFrame(data)


def test_feature_contract_count_and_names() -> None:
    window = _make_synthetic_window()
    feats = compute_window_features(window)
    assert feats is not None

    expected_stats = ("mean", "std", "min", "max", "range", "zero_crossing_rate", "energy")
    expected_names = [f"{ch}__{stat}" for ch in SENSOR_CHANNELS for stat in expected_stats]
    expected_names += [f"corr__{ca}__{cb}" for ca, cb in ACC_CORR_PAIRS]

    assert len(feats) == 73
    assert list(feats.keys()) == expected_names
    assert all(np.isfinite(v) for v in feats.values())


def test_missing_channel_falls_back_to_zeros() -> None:
    window = _make_synthetic_window().drop(columns=["heart_rate"])
    feats = compute_window_features(window)
    assert feats is not None
    assert feats["heart_rate__mean"] == 0.0
    assert feats["heart_rate__energy"] == 0.0


def test_majority_vote() -> None:
    labels = np.array([4, 4, 4, 1, 4])
    label, frac = majority_vote(labels)
    assert label == 4
    assert frac == 0.8


def test_extract_windows_no_cross_subject_leakage() -> None:
    rng = np.random.default_rng(123)
    frames = []
    for sid, act in [(101, 1), (102, 4)]:
        rows = 300
        d = {ch: rng.normal(0.0, 1.0, size=rows) for ch in SENSOR_CHANNELS}
        d["activity_id"] = act
        d["subject_id"] = sid
        frames.append(pd.DataFrame(d))
    df = pd.concat(frames, ignore_index=True)

    feat_df = extract_windows(df, window_size=200, stride=100)
    # Each subject has 300 rows -> 2 windows (0..200, 100..300)
    assert len(feat_df) == 4
    assert set(feat_df["subject_id"].unique()) == {101, 102}
    assert set(feat_df[feat_df["subject_id"] == 101]["activity_id"].unique()) == {1}
    assert set(feat_df[feat_df["subject_id"] == 102]["activity_id"].unique()) == {4}
    assert set(ACTIVITY_LABELS.keys()) >= {1, 4}
