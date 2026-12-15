"""Real-time feature extraction pipeline matching ml/src/feature_engineering.py."""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Feature Contract — MUST match ml/src/feature_engineering.py exactly
# ---------------------------------------------------------------------------

WINDOW_SIZE = 200
STRIDE = 100
MIN_VALID_PCT = 0.80

SENSOR_CHANNELS: list[str] = [
    "imu_hand_acc1_x",
    "imu_hand_acc1_y",
    "imu_hand_acc1_z",
    "imu_hand_gyro_x",
    "imu_hand_gyro_y",
    "imu_hand_gyro_z",
    "imu_chest_acc1_x",
    "imu_chest_acc1_y",
    "imu_chest_acc1_z",
    "heart_rate",
]

ACC_CORR_PAIRS: list[tuple[str, str]] = [
    ("imu_hand_acc1_x", "imu_hand_acc1_y"),
    ("imu_hand_acc1_x", "imu_hand_acc1_z"),
    ("imu_hand_acc1_y", "imu_hand_acc1_z"),
]

CHANNEL_STATS: tuple[str, ...] = (
    "mean",
    "std",
    "min",
    "max",
    "range",
    "zero_crossing_rate",
    "energy",
)

ACTIVITY_LABELS: dict[int, str] = {
    1: "lying",
    2: "sitting",
    3: "standing",
    4: "walking",
    5: "running",
    6: "cycling",
    7: "nordic_walking",
    12: "ascending_stairs",
    13: "descending_stairs",
    24: "rope_jumping",
}


class DataQuality(str, enum.Enum):
    """Telemetry window quality classification."""

    GOOD = "good"
    DEGRADED = "degraded"
    MISSING = "missing"


@dataclass(slots=True)
class FeatureExtractionResult:
    """Result of extracting features from a sensor window."""

    features: dict[str, float]
    feature_vector: np.ndarray
    feature_names: list[str]
    data_quality: DataQuality
    completeness_ratio: float
    missing_channels: list[str] = field(default_factory=list)
    sample_count: int = 0


def _zero_crossing_rate(x: np.ndarray) -> float:
    """Fraction of consecutive sign changes in the signal."""
    if len(x) < 2:
        return 0.0
    signs = np.sign(x - np.nanmean(x))
    return float(np.sum(np.abs(np.diff(signs)) > 0)) / (len(x) - 1)


def _energy(x: np.ndarray) -> float:
    """Mean squared value (energy proxy)."""
    if len(x) == 0:
        return 0.0
    return float(np.nansum(x ** 2) / len(x))


class FeaturePipeline:
    """Extracts the 73-feature PAMAP2-compatible vector from sensor windows."""

    def __init__(
        self,
        window_size: int = WINDOW_SIZE,
        min_valid_pct: float = MIN_VALID_PCT,
        channels: Sequence[str] | None = None,
    ) -> None:
        self.window_size = window_size
        self.min_valid_pct = min_valid_pct
        self.channels = list(channels) if channels is not None else list(SENSOR_CHANNELS)
        self.feature_names = self._build_feature_names()

    def _build_feature_names(self) -> list[str]:
        names: list[str] = []
        for ch in self.channels:
            for stat in CHANNEL_STATS:
                names.append(f"{ch}__{stat}")
        for ca, cb in ACC_CORR_PAIRS:
            names.append(f"corr__{ca}__{cb}")
        return names

    def extract_from_dataframe(self, window: pd.DataFrame) -> FeatureExtractionResult:
        """Extract features and assess data quality from a window DataFrame."""
        if window.empty:
            zeros = {name: 0.0 for name in self.feature_names}
            return FeatureExtractionResult(
                features=zeros,
                feature_vector=np.zeros(len(self.feature_names), dtype=float),
                feature_names=list(self.feature_names),
                data_quality=DataQuality.MISSING,
                completeness_ratio=0.0,
                missing_channels=list(self.channels),
                sample_count=0,
            )

        n_rows = len(window)
        expected_min_samples = max(1, int(min(self.window_size, n_rows) * self.min_valid_pct))
        features: dict[str, float] = {}
        missing_channels: list[str] = []
        valid_counts: list[float] = []

        for ch in self.channels:
            if ch not in window.columns:
                missing_channels.append(ch)
                valid_counts.append(0.0)
                for stat in CHANNEL_STATS:
                    features[f"{ch}__{stat}"] = 0.0
                continue

            vals = pd.to_numeric(window[ch], errors="coerce").to_numpy(dtype=float)
            valid = vals[~np.isnan(vals)]
            n_valid = len(valid)
            valid_counts.append(n_valid / max(n_rows, 1))

            if n_valid == 0 or (n_rows >= self.window_size and n_valid < int(self.window_size * self.min_valid_pct)):
                missing_channels.append(ch)
                for stat in CHANNEL_STATS:
                    features[f"{ch}__{stat}"] = 0.0
                continue
            if n_valid < expected_min_samples:
                missing_channels.append(ch)
                for stat in CHANNEL_STATS:
                    features[f"{ch}__{stat}"] = 0.0
                continue

            features[f"{ch}__mean"] = float(np.nanmean(vals))
            features[f"{ch}__std"] = float(np.nanstd(vals))
            features[f"{ch}__min"] = float(np.nanmin(vals))
            features[f"{ch}__max"] = float(np.nanmax(vals))
            features[f"{ch}__range"] = float(np.nanmax(vals) - np.nanmin(vals))
            features[f"{ch}__zero_crossing_rate"] = _zero_crossing_rate(valid)
            features[f"{ch}__energy"] = _energy(valid)

        for ca, cb in ACC_CORR_PAIRS:
            pair_name = f"corr__{ca}__{cb}"
            if ca in window.columns and cb in window.columns:
                va = pd.to_numeric(window[ca], errors="coerce").to_numpy(dtype=float)
                vb = pd.to_numeric(window[cb], errors="coerce").to_numpy(dtype=float)
                mask = ~(np.isnan(va) | np.isnan(vb))
                if int(mask.sum()) >= 2:
                    corr = np.corrcoef(va[mask], vb[mask])[0, 1]
                    features[pair_name] = float(corr) if np.isfinite(corr) else 0.0
                else:
                    features[pair_name] = 0.0
            else:
                features[pair_name] = 0.0

        completeness = float(np.mean(valid_counts)) if valid_counts else 0.0
        quality = self._assess_quality(completeness, len(missing_channels), n_rows)
        vector = np.array([features[name] for name in self.feature_names], dtype=float)

        return FeatureExtractionResult(
            features=features,
            feature_vector=vector,
            feature_names=list(self.feature_names),
            data_quality=quality,
            completeness_ratio=round(completeness, 4),
            missing_channels=missing_channels,
            sample_count=n_rows,
        )

    def extract_from_readings(self, readings: Sequence[Mapping[str, Any]]) -> FeatureExtractionResult:
        """Convert long-format sensor reading dicts into a wide window and extract features."""
        if not readings:
            return self.extract_from_dataframe(pd.DataFrame())

        df = pd.DataFrame(readings)
        if "metric_type" in df.columns and "value" in df.columns:
            if "timestamp" in df.columns:
                # SQLite returns naive datetimes while API/simulator payloads are
                # timezone-aware. Normalise before pivoting or pandas cannot
                # sort a mixed index.
                df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
                wide = df.pivot_table(
                    index="timestamp",
                    columns="metric_type",
                    values="value",
                    aggfunc="mean",
                ).sort_index()
            else:
                grouped: dict[str, list[float]] = {}
                for row in readings:
                    metric = str(row["metric_type"])
                    grouped.setdefault(metric, []).append(float(row["value"]))
                max_len = max((len(v) for v in grouped.values()), default=0)
                padded = {
                    k: v + [np.nan] * (max_len - len(v))
                    for k, v in grouped.items()
                }
                wide = pd.DataFrame(padded)
            return self.extract_from_dataframe(wide)

        return self.extract_from_dataframe(df)

    def _assess_quality(
        self,
        completeness: float,
        missing_channel_count: int,
        sample_count: int,
    ) -> DataQuality:
        if sample_count == 0 or completeness < 0.25 or missing_channel_count >= len(self.channels):
            return DataQuality.MISSING
        if completeness < self.min_valid_pct or missing_channel_count > 0:
            return DataQuality.DEGRADED
        return DataQuality.GOOD
