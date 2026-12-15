"""Simulation session lifecycle, persistence and background execution."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import NotFoundError, SimulationError
from app.db.session import get_session_factory
from app.models.alert import Alert
from app.models.assessment import AIAssessment, Recommendation
from app.models.device import Device
from app.models.organization import Department
from app.models.sensor import ActivitySegment, SensorReading
from app.models.simulation import SimulationSession, SimulationStatus
from app.models.user import User
from app.models.worker import BreakRecord, TaskAssignment, TaskDefinition, WorkerProfile
from app.schemas.simulation import SimulationConfig
from app.simulation.sensor_generator import generate_tick
from app.simulation.scenarios import get_scenario
from app.simulation.worker_generator import SyntheticWorker, generate_workers

logger = logging.getLogger(__name__)


@dataclass
class RunState:
    session_id: uuid.UUID
    task: asyncio.Task | None = None
    paused: bool = False
    stop_event: asyncio.Event = field(default_factory=asyncio.Event)
    recent: deque[dict[str, Any]] = field(default_factory=lambda: deque(maxlen=200))
    step: int = 0
    throughput: int = 0


class SimulationManager:
    """Single manager instance; enforces concurrency and cancellation."""

    def __init__(self) -> None:
        self.runs: dict[uuid.UUID, RunState] = {}
        self._lock = asyncio.Lock()

    async def start(
        self,
        db: AsyncSession,
        *,
        org_id: uuid.UUID,
        user: User,
        config: SimulationConfig,
        scenario_key: str | None,
        seed: int,
    ) -> SimulationSession:
        cfg = get_settings()
        if not cfg.SIMULATION_ENABLED:
            raise SimulationError("Simulation is disabled by configuration")
        if config.worker_count > cfg.SIMULATION_MAX_WORKERS:
            raise SimulationError(f"Maximum {cfg.SIMULATION_MAX_WORKERS} workers allowed")
        if config.departments > cfg.SIMULATION_MAX_DEPT:
            raise SimulationError(f"Maximum {cfg.SIMULATION_MAX_DEPT} departments allowed")
        if config.speed_multiplier > cfg.SIMULATION_MAX_SPEED:
            raise SimulationError(f"Maximum speed is {cfg.SIMULATION_MAX_SPEED}x")
        if config.missing_data_rate > cfg.SIMULATION_MAX_MISSING_RATE:
            raise SimulationError("Missing-data rate exceeds configured maximum")

        scenario = get_scenario(scenario_key)
        async with self._lock:
            existing = list(
                (
                    await db.execute(
                        select(SimulationSession).where(
                            SimulationSession.org_id == org_id,
                            SimulationSession.status.in_(
                                [SimulationStatus.RUNNING, SimulationStatus.PAUSED]
                            ),
                        )
                    )
                ).scalars()
            )
            if existing:
                raise SimulationError("A simulation is already active; stop it before starting another")

            session = SimulationSession(
                org_id=org_id,
                created_by=user.id,
                name=f"{config.name} — {scenario.name}",
                status=SimulationStatus.PENDING,
                worker_count=config.worker_count,
                speed_multiplier=config.speed_multiplier,
                missing_data_rate=max(config.missing_data_rate, scenario.missing_data_rate),
                noise_level=max(config.noise_level, scenario.noise_level),
                events_generated=0,
                started_at=datetime.now(timezone.utc),
                config_json={
                    "scenario": scenario.key,
                    "seed": seed,
                    "duration_minutes": config.duration_minutes,
                    "departments": config.departments,
                    "disconnect_rate": scenario.disconnect_rate,
                },
            )
            db.add(session)
            await db.flush()

            await self._provision_workers(
                db, org_id, session.id, config, scenario.key, seed
            )
            await db.commit()

        state = RunState(session_id=session.id)
        self.runs[session.id] = state
        state.task = asyncio.create_task(
            self._run(state, org_id, config, scenario.key, seed),
            name=f"sim-{session.id.hex[:8]}",
        )
        return session

    async def _provision_workers(
        self,
        db: AsyncSession,
        org_id: uuid.UUID,
        session_id: uuid.UUID,
        config: SimulationConfig,
        scenario_key: str,
        seed: int,
    ) -> None:
        depts = (
            await db.execute(select(Department).where(Department.org_id == org_id).order_by(Department.name))
        ).scalars()
        dept_rows = list(depts)
        needed = config.departments - len(dept_rows)
        for i in range(max(0, needed)):
            dept = Department(
                org_id=org_id, name=f"Sim Department {i + 1}", description="Synthetic demonstration department"
            )
            db.add(dept)
            dept_rows.append(dept)
        await db.flush()

        tasks = (
            await db.execute(select(TaskDefinition).where(TaskDefinition.org_id == org_id))
        ).scalars()
        task_rows = list(tasks)
        if not task_rows:
            for name, demand in [
                ("Visual inspection (SIM)", "low"),
                ("Assembly station (SIM)", "medium"),
                ("Material handling (SIM)", "high"),
            ]:
                t = TaskDefinition(
                    org_id=org_id,
                    name=name,
                    description="Synthetic task used by the demonstration simulator",
                    physical_demand_level=demand,  # type: ignore[arg-type]
                )
                db.add(t)
                task_rows.append(t)
            await db.flush()

        sim_workers = generate_workers(config.worker_count, config.departments, seed, session_id)
        now = datetime.now(timezone.utc)
        for i, sw in enumerate(sim_workers):
            worker = WorkerProfile(
                id=sw.worker_id,
                org_id=org_id,
                dept_id=dept_rows[i % len(dept_rows)].id,
                employee_id=f"SIM-{session_id.hex[:6]}-{seed}-{i:04d}",
                display_name=sw.display_name,
                is_simulated=True,
                simulation_session_id=session_id,
                activity_profile=sw.profile,
            )
            db.add(worker)
        # Flush worker_profiles before inserting devices/task_assignments/breaks (PostgreSQL FK order).
        await db.flush()

        for i, sw in enumerate(sim_workers):
            device = Device(
                id=sw.device_id,
                org_id=org_id,
                worker_id=sw.worker_id,
                device_type="simulated_wrist_imu",
                vendor="HumanFirst Simulator",
                model="SIM-IMU-1",
                connection_status="connected",
                last_seen=now,
                is_simulated=True,
                metadata_json={"session_id": str(session_id), "seed": seed},
            )
            db.add(device)
            db.add(
                TaskAssignment(
                    worker_id=sw.worker_id,
                    task_def_id=task_rows[i % len(task_rows)].id,
                    assigned_at=now,
                    status="in_progress",
                )
            )
            if scenario_key == "recovery":
                db.add(
                    BreakRecord(
                        worker_id=sw.worker_id,
                        org_id=org_id,
                        started_at=now - timedelta(minutes=12),
                        ended_at=now - timedelta(minutes=7),
                        break_type="scheduled",
                        source="simulator",
                    )
                )
        await db.flush()

    async def _run(
        self,
        state: RunState,
        org_id: uuid.UUID,
        config: SimulationConfig,
        scenario_key: str,
        seed: int,
    ) -> None:
        """Background tick loop: generates events through the real ingestion path."""
        from app.schemas.sensor import SensorReadingCreate
        from app.services.sensor_service import ingest_batch

        factory = get_session_factory()
        sim_workers = generate_workers(config.worker_count, config.departments, seed, state.session_id)
        base = datetime.now(timezone.utc)
        interval_sim_seconds = 1.0
        tick_wall_seconds = max(0.05, interval_sim_seconds / config.speed_multiplier)
        total_ticks = max(1, int(config.duration_minutes * 60 / (interval_sim_seconds * config.speed_multiplier)))
        scenario = get_scenario(scenario_key)
        try:
            while state.step < total_ticks and not state.stop_event.is_set():
                if state.paused:
                    await asyncio.sleep(0.25)
                    continue
                ts = base + timedelta(seconds=state.step * interval_sim_seconds * config.speed_multiplier)
                readings: list[SensorReadingCreate] = []
                for sw in sim_workers:
                    tick = generate_tick(
                        sw,
                        ts,
                        session_id=state.session_id,
                        noise_level=config.noise_level,
                        missing_rate=state_missing_rate(config, scenario.missing_data_rate),
                        disconnect_rate=scenario.disconnect_rate,
                        scenario=scenario_key,
                        interval_seconds=interval_sim_seconds * config.speed_multiplier,
                    )
                    if not tick.readings:
                        # A disconnected device still emits a quality-zero marker so dashboards show missing data.
                        readings.append(
                            SensorReadingCreate(
                                worker_id=sw.worker_id,
                                device_id=sw.device_id,
                                timestamp=ts,
                                metric_type="heart_rate",
                                value=0.0,
                                unit="bpm",
                                quality_score=0.0,
                                is_simulated=True,
                                source="simulator",  # type: ignore[arg-type]
                                session_id=state.session_id,
                            )
                        )
                    readings.extend(tick.readings)

                async with factory() as db:
                    result = await ingest_batch(
                        db,
                        org_id,
                        readings,
                        is_simulated=True,
                        interval_seconds=interval_sim_seconds * config.speed_multiplier,
                        publish=True,
                    )
                    session = await db.get(SimulationSession, state.session_id)
                    if session is not None:
                        session.events_generated += result["accepted"]
                        if state.step == 0:
                            session.status = SimulationStatus.RUNNING
                    await db.commit()
                    state.throughput = result["accepted"]
                    for outcome in result["outcomes"]:
                        state.recent.append(
                            {
                                "session_id": str(state.session_id),
                                "timestamp": ts.isoformat(),
                                "worker_id": outcome.get("worker_id"),
                                "event_type": "assessment.created",
                                "activity": outcome.get("activity_class"),
                                "risk_level": outcome.get("risk_level"),
                                "risk_score": outcome.get("risk_score"),
                                "assessment_id": outcome.get("assessment_id"),
                                "is_simulated": True,
                                "payload": {
                                    "activity_class": outcome.get("activity_class"),
                                    "risk_level": outcome.get("risk_level"),
                                    "risk_score": outcome.get("risk_score"),
                                    "data_quality": outcome.get("data_quality"),
                                    "model_version": outcome.get("model_version"),
                                    "reason_codes": outcome.get("reason_codes"),
                                    "is_simulated": True,
                                },
                            }
                        )
                state.step += 1
                await asyncio.sleep(tick_wall_seconds)
            async with factory() as db:
                session = await db.get(SimulationSession, state.session_id)
                if session is not None and session.status != SimulationStatus.STOPPED:
                    session.status = SimulationStatus.COMPLETED
                    session.ended_at = datetime.now(timezone.utc)
                await db.commit()
        except asyncio.CancelledError:
            logger.info("Simulation %s cancelled", state.session_id)
        except Exception:
            logger.exception("Simulation %s failed", state.session_id)
            async with factory() as db:
                session = await db.get(SimulationSession, state.session_id)
                if session is not None:
                    session.status = SimulationStatus.FAILED
                    session.ended_at = datetime.now(timezone.utc)
                await db.commit()
        finally:
            self.runs.pop(state.session_id, None)

    async def set_status(self, db: AsyncSession, session_id: uuid.UUID, status: SimulationStatus) -> SimulationSession:
        # Cancel and drain the background writer before opening the control-plane
        # transaction. Holding a read transaction while the writer commits can
        # deadlock SQLite and produce a spurious HTTP 503 on stop.
        state = self.runs.get(session_id)
        if status == SimulationStatus.PAUSED:
            if state is None:
                raise SimulationError("Simulation is not running")
            state.paused = True
        elif status == SimulationStatus.RUNNING:
            if state is None:
                raise SimulationError("Simulation is not active")
            state.paused = False
        elif status == SimulationStatus.STOPPED:
            if state is not None:
                state.stop_event.set()
                if state.task:
                    state.task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await state.task
        else:
            raise SimulationError(f"Unsupported transition: {status.value}")

        session = await db.get(SimulationSession, session_id)
        if session is None:
            raise NotFoundError("Simulation session not found")
        if status == SimulationStatus.STOPPED:
            session.status = SimulationStatus.STOPPED
            session.ended_at = datetime.now(timezone.utc)
        else:
            session.status = status
        await db.commit()
        return session

    async def reset(self, db: AsyncSession, session_id: uuid.UUID) -> dict[str, Any]:
        """Stop the session and explicitly remove its demo-generated records."""
        # Drain any in-flight writer before this request starts its transaction.
        state = self.runs.get(session_id)
        if state is not None:
            state.stop_event.set()
            if state.task:
                state.task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await state.task
            self.runs.pop(session_id, None)

        session = await db.get(SimulationSession, session_id)
        if session is None:
            raise NotFoundError("Simulation session not found")

        worker_ids = list(
            (
                await db.execute(
                    select(WorkerProfile.id).where(WorkerProfile.simulation_session_id == session_id)
                )
            ).scalars()
        )
        for model, column in (
            (SensorReading, SensorReading.session_id),
            (AIAssessment, AIAssessment.session_id),
            (ActivitySegment, ActivitySegment.worker_id),
            (Alert, Alert.worker_id),
            (Recommendation, Recommendation.worker_id),
            (BreakRecord, BreakRecord.worker_id),
            (TaskAssignment, TaskAssignment.worker_id),
            (Device, Device.worker_id),
        ):
            if column in (SensorReading.session_id, AIAssessment.session_id):
                await db.execute(delete(model).where(column == session_id))
            elif worker_ids:
                await db.execute(delete(model).where(column.in_(worker_ids)))
        if worker_ids:
            await db.execute(delete(WorkerProfile).where(WorkerProfile.id.in_(worker_ids)))
        await db.execute(delete(SimulationSession).where(SimulationSession.id == session_id))
        await db.commit()
        return {"session_id": str(session_id), "deleted": True, "workers_removed": len(worker_ids)}

    def status_view(self, session: SimulationSession) -> dict[str, Any]:
        state = self.runs.get(session.id)
        return {
            "id": session.id,
            "org_id": session.org_id,
            "name": session.name,
            "status": session.status,
            "worker_count": session.worker_count,
            "speed_multiplier": session.speed_multiplier,
            "missing_data_rate": session.missing_data_rate,
            "noise_level": session.noise_level,
            "events_generated": session.events_generated,
            "started_at": session.started_at,
            "ended_at": session.ended_at,
            "throughput_last_tick": state.throughput if state else 0,
            "ticks_completed": state.step if state else None,
            "connected_websocket_clients": manager_count(),
        }

    def recent_events(self, session_id: uuid.UUID) -> list[dict[str, Any]]:
        state = self.runs.get(session_id)
        return list(state.recent) if state else []


def manager_count() -> int:
    from app.ws.manager import manager

    return manager.connection_count


def state_missing_rate(config: SimulationConfig, scenario_rate: float) -> float:
    return max(config.missing_data_rate, scenario_rate)


simulation_manager = SimulationManager()
