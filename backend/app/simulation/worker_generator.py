"""Deterministic fictional workforce generation for demonstrations."""
from __future__ import annotations

import random
import uuid
from typing import Any

FIRST_NAMES = [
    "Aarav", "Priya", "Rohan", "Meera", "Arjun", "Diya", "Kabir", "Ananya",
    "Vikram", "Ishita", "Nikhil", "Sana", "Dev", "Riya", "Manish", "Tara",
]
LAST_NAMES = [
    "Sharma", "Verma", "Patel", "Rao", "Iyer", "Singh", "Nair", "Kulkarni",
    "Bose", "Joshi", "Mehta", "Hegde", "Pillai", "Reddy", "Ghosh", "Das",
]
DEPARTMENTS = ["Assembly", "Packaging", "Quality", "Logistics", "Maintenance"]
ACTIVITY_PROFILES = ["mixed", "mostly_walking", "mostly_standing", "high_movement"]
TASKS = {
    "low": ["Visual inspection", "Label checking"],
    "medium": ["Assembly line", "Packing station"],
    "high": ["Material handling", "Machine loading"],
}


class SyntheticWorker:
    """In-memory simulation state for one fictional worker."""

    def __init__(
        self,
        worker_id: uuid.UUID,
        device_id: uuid.UUID,
        display_name: str,
        department: str,
        profile: str,
        activity: str,
        rng: random.Random,
    ) -> None:
        self.worker_id = worker_id
        self.device_id = device_id
        self.display_name = display_name
        self.department = department
        self.profile = profile
        self.activity = activity
        self.rng = rng
        self.activity_elapsed = 0.0
        self.on_break = False
        self.connected = True
        self.heart_rate_baseline = rng.uniform(68, 82)


def generate_workers(
    count: int, department_count: int, seed: int, session_id: uuid.UUID | None = None
) -> list[SyntheticWorker]:
    """Create reproducible fictional workers and deterministic identities.

    Identities include the simulation session so that repeating a demo with the
    same seed cannot collide with workers left behind by an earlier run.
    """
    rng = random.Random(seed)
    identity = f"{seed}-{session_id}" if session_id is not None else str(seed)
    names = rng.sample(FIRST_NAMES, min(count, len(FIRST_NAMES)))
    surnames = rng.sample(LAST_NAMES, min(count, len(LAST_NAMES)))
    depts = DEPARTMENTS[: max(1, min(department_count, len(DEPARTMENTS)))]
    workers: list[SyntheticWorker] = []
    for i in range(count):
        first = names[i % len(names)]
        last = surnames[i % len(surnames)]
        profile = ACTIVITY_PROFILES[i % len(ACTIVITY_PROFILES)]
        workers.append(
            SyntheticWorker(
                worker_id=uuid.uuid5(uuid.NAMESPACE_URL, f"humanfirst-demo-worker-{identity}-{i}"),
                device_id=uuid.uuid5(uuid.NAMESPACE_URL, f"humanfirst-demo-device-{identity}-{i}"),
                display_name=f"{first} {last} (SIM)",
                department=depts[i % len(depts)],
                profile=profile,
                activity="standing",
                rng=random.Random(seed + i),
            )
        )
    return workers
