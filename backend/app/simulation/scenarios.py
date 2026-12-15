"""Named demonstration presets. These are not clinical scenarios."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Scenario:
    key: str
    name: str
    description: str
    missing_data_rate: float = 0.0
    noise_level: float = 0.05
    disconnect_rate: float = 0.0


SCENARIOS: dict[str, Scenario] = {
    "normal": Scenario(
        "normal", "Normal shift", "Mixed activity with normal break behaviour and clean telemetry."
    ),
    "high_workload": Scenario(
        "high_workload", "High physical workload", "Sustained high-intensity movement indicates elevated workload.",
        noise_level=0.08,
    ),
    "no_break": Scenario(
        "no_break", "Extended activity without a recorded break",
        "Continuous activity with no break records to demonstrate recovery-break recommendations.",
    ),
    "device_disconnected": Scenario(
        "device_disconnected", "Device disconnected",
        "Frequent simulated disconnections produce missing-data alerts, not confident risk scores.",
        disconnect_rate=0.12,
    ),
    "missing_measurements": Scenario(
        "missing_measurements", "Missing sensor measurements",
        "Elevated missing-data rate shows quality degradation and capped confidence.",
        missing_data_rate=0.35,
    ),
    "sustained_department": Scenario(
        "sustained_department", "Department experiencing sustained workload",
        "All workers show sustained high movement to demonstrate team-level trends.",
        noise_level=0.06,
    ),
    "recovery": Scenario(
        "recovery", "Recovery after a break",
        "Workers take recorded breaks; indicators should reduce after rest.",
    ),
    "uneven_tasks": Scenario(
        "uneven_tasks", "Uneven task distribution",
        "Some workers receive high-demand assignments while others remain light.",
    ),
}


def get_scenario(key: str | None) -> Scenario:
    return SCENARIOS.get(key or "normal", SCENARIOS["normal"])


def list_scenarios() -> list[dict[str, str]]:
    return [
        {"key": s.key, "name": s.name, "description": s.description}
        for s in SCENARIOS.values()
    ]
