"""Activity-dependent synthetic telemetry with temporal continuity."""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.schemas.sensor import SensorReadingCreate
from app.simulation.worker_generator import SyntheticWorker

# Activity profiles: (acceleration scale, gyro scale, heart-rate target)
PROFILES: dict[str, tuple[float, float, float]] = {
    "lying": (0.15, 0.02, 66),
    "sitting": (0.35, 0.04, 72),
    "standing": (0.9, 0.08, 82),
    "walking": (3.2, 0.35, 104),
    "running": (8.5, 0.9, 148),
    "cycling": (5.0, 0.55, 128),
}
TRANSITIONS: dict[str, list[tuple[str, float]]] = {
    "sitting": [("sitting", 0.72), ("standing", 0.23), ("walking", 0.05)],
    "standing": [("standing", 0.60), ("walking", 0.32), ("sitting", 0.08)],
    "walking": [("walking", 0.60), ("standing", 0.30), ("running", 0.10)],
    "running": [("running", 0.55), ("walking", 0.40), ("standing", 0.05)],
    "cycling": [("cycling", 0.75), ("standing", 0.25)],
}


@dataclass(slots=True)
class SensorTick:
    readings: list[SensorReadingCreate]
    activity: str
    connected: bool
    missing: bool


def transition_activity(worker: SyntheticWorker, interval_seconds: float, scenario: str) -> str:
    """Markov-like transitions with dwell time, not independent random values."""
    worker.activity_elapsed += interval_seconds
    if worker.on_break:
        return "sitting"
    if scenario == "no_break" and worker.activity_elapsed < 45 * 60:
        return "walking" if worker.profile != "mostly_standing" else "standing"
    if scenario == "high_workload" and worker.activity_elapsed < 20 * 60:
        return "running" if worker.activity != "sitting" else "walking"
    if worker.activity_elapsed < 12.0:
        return worker.activity
    pool = TRANSITIONS.get(worker.activity, [("standing", 1.0)])
    choices = [item[0] for item in pool]
    weights = [item[1] for item in pool]
    if worker.profile == "mostly_sitting":
        weights = [w * (2.0 if c == "sitting" else 0.5) for c, w in zip(choices, weights)]
    if worker.profile == "high_movement":
        weights = [w * (2.0 if c in {"walking", "running"} else 0.5) for c, w in zip(choices, weights)]
    worker.activity = worker.rng.choices(choices, weights=weights, k=1)[0]
    worker.activity_elapsed = 0.0
    return worker.activity


def generate_tick(
    worker: SyntheticWorker,
    timestamp: datetime,
    *,
    session_id: uuid.UUID,
    noise_level: float,
    missing_rate: float,
    disconnect_rate: float,
    scenario: str,
    interval_seconds: float,
) -> SensorTick:
    """Produce one coherent multi-channel sensor event for a worker."""
    rng = worker.rng
    activity = transition_activity(worker, interval_seconds, scenario)
    if rng.random() < disconnect_rate:
        worker.connected = False
    elif rng.random() < 0.25:
        worker.connected = True
    if scenario == "device_disconnected" and rng.random() < 0.08:
        worker.connected = False
    if not worker.connected:
        return SensorTick([], activity, False, True)

    acc_scale, gyro_scale, hr_target = PROFILES[activity]
    noise = max(0.0, min(1.0, noise_level))
    phase = timestamp.timestamp() * 2.0
    missing = rng.random() < missing_rate
    readings: list[SensorReadingCreate] = []

    def add(metric: str, value: float, unit: str, quality: float) -> None:
        readings.append(
            SensorReadingCreate(
                worker_id=worker.worker_id,
                device_id=worker.device_id,
                timestamp=timestamp,
                metric_type=metric,
                value=round(float(value), 4),
                unit=unit,
                quality_score=round(quality, 2),
                is_simulated=True,
                source="simulator",  # type: ignore[arg-type]
                session_id=session_id,
            )
        )

    channels = [
        ("imu_hand_acc1_x", acc_scale * math.sin(phase) + rng.gauss(0, noise * acc_scale * 0.15), "m/s2"),
        ("imu_hand_acc1_y", acc_scale * math.cos(phase * 1.3) + rng.gauss(0, noise * acc_scale * 0.15), "m/s2"),
        ("imu_hand_acc1_z", 9.81 + rng.gauss(0, noise * acc_scale * 0.1), "m/s2"),
        ("imu_hand_gyro_x", gyro_scale * math.sin(phase * 0.7) + rng.gauss(0, noise * gyro_scale * 0.2), "rad/s"),
        ("imu_hand_gyro_y", gyro_scale * math.cos(phase * 0.9) + rng.gauss(0, noise * gyro_scale * 0.2), "rad/s"),
        ("imu_hand_gyro_z", gyro_scale * math.sin(phase * 0.5) + rng.gauss(0, noise * gyro_scale * 0.2), "rad/s"),
        ("imu_chest_acc1_x", acc_scale * 0.7 * math.sin(phase + 0.4) + rng.gauss(0, noise * acc_scale * 0.1), "m/s2"),
        ("imu_chest_acc1_y", acc_scale * 0.6 * math.cos(phase + 0.2) + rng.gauss(0, noise * acc_scale * 0.1), "m/s2"),
        ("imu_chest_acc1_z", 9.81 + rng.gauss(0, noise * acc_scale * 0.1), "m/s2"),
    ]
    for metric, value, unit in channels:
        quality = 0.0 if missing else round(1.0 - noise * 0.3, 2)
        add(metric, value if not missing else 0.0, unit, quality)
    hr = worker.heart_rate_baseline + (hr_target - worker.heart_rate_baseline) * 0.7
    add("heart_rate", hr if not missing else 0.0, "bpm", 0.0 if missing else 0.9)
    return SensorTick(readings, activity, True, missing)
