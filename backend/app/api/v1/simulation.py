"""Simulation control plane. All mutations require simulation permissions."""
from __future__ import annotations

import random
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.api.dependencies import require_permission
from app.core.config import get_settings
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.simulation import SimulationSession, SimulationStatus
from app.schemas.simulation import (
    SimulationConfig,
    SimulationEventResponse,
    SimulationStartResponse,
    SimulationStatusResponse,
)
from app.services import simulation_service
from app.simulation.scenarios import list_scenarios

router = APIRouter(prefix="/simulation", tags=["simulation"])


@router.get("/scenarios", summary="Available demonstration scenario presets")
async def scenarios(user=Depends(require_permission(Permission.RUN_SIMULATION))):
    return {"items": list_scenarios()}


@router.post("/start", response_model=SimulationStartResponse, summary="Start a bounded simulation")
async def start(
    config: SimulationConfig,
    scenario: str | None = Query(default="normal", max_length=50),
    seed: int | None = Query(default=None, ge=0, le=2_147_483_647),
    user=Depends(require_permission(Permission.RUN_SIMULATION)),
    db=Depends(get_db),
):
    session = await simulation_service.simulation_manager.start(
        db,
        org_id=user.org_id,
        user=user,
        config=config,
        scenario_key=scenario,
        seed=seed if seed is not None else random.randint(0, 100_000),
    )
    return SimulationStartResponse(
        session_id=session.id,
        name=session.name,
        status=session.status,
        worker_count=session.worker_count,
        started_at=session.started_at,
    )


@router.get("/{session_id}", response_model=SimulationStatusResponse, summary="Simulation session status")
async def status(
    session_id: uuid.UUID,
    user=Depends(require_permission(Permission.RUN_SIMULATION)),
    db=Depends(get_db),
):
    session = await db.get(SimulationSession, session_id)
    if session is None or session.org_id != user.org_id:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Simulation session not found")
    return simulation_service.simulation_manager.status_view(session)


@router.get("/{session_id}/events", summary="Recent generated events for a session")
async def events(
    session_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=200),
    user=Depends(require_permission(Permission.RUN_SIMULATION)),
    db=Depends(get_db),
):
    session = await db.get(SimulationSession, session_id)
    if session is None or session.org_id != user.org_id:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Simulation session not found")
    # Live runs keep a short in-memory tail for the dashboard. Once a run ends
    # (or after a server restart) that tail is gone, so reconstruct the same
    # event shape from the assessments persisted for this session.
    from app.models.assessment import AIAssessment

    live = simulation_service.simulation_manager.recent_events(session_id)
    items = list(reversed(live))
    seen = {str(item.get("assessment_id")) for item in items if item.get("assessment_id")}
    rows = list(
        (
            await db.execute(
                select(AIAssessment)
                .where(AIAssessment.session_id == session_id)
                .order_by(AIAssessment.assessed_at.desc())
                .limit(limit)
            )
        ).scalars()
    )
    for assessment in rows:
        if str(assessment.id) in seen:
            continue
        severity = assessment.risk_level.value if hasattr(assessment.risk_level, "value") else assessment.risk_level
        items.append(
            {
                "session_id": str(session_id),
                "timestamp": assessment.assessed_at.isoformat(),
                "worker_id": str(assessment.worker_id),
                "event_type": "assessment.created",
                "activity": assessment.activity_class,
                "risk_level": severity,
                "risk_score": assessment.risk_score,
                "assessment_id": str(assessment.id),
                "is_simulated": assessment.is_simulated,
                "payload": {
                    "activity_class": assessment.activity_class,
                    "risk_level": severity,
                    "risk_score": assessment.risk_score,
                    "data_quality": assessment.data_quality,
                    "model_version": assessment.model_version,
                    "reason_codes": assessment.reason_codes,
                    "is_simulated": assessment.is_simulated,
                },
            }
        )
    return {"items": items[:limit], "events_generated": session.events_generated}


@router.post("/{session_id}/pause", summary="Pause event generation")
async def pause(
    session_id: uuid.UUID,
    user=Depends(require_permission(Permission.MANAGE_SIMULATION)),
    db=Depends(get_db),
):
    session = await simulation_service.simulation_manager.set_status(db, session_id, SimulationStatus.PAUSED)
    return simulation_service.simulation_manager.status_view(session)


@router.post("/{session_id}/resume", summary="Resume a paused simulation")
async def resume(
    session_id: uuid.UUID,
    user=Depends(require_permission(Permission.MANAGE_SIMULATION)),
    db=Depends(get_db),
):
    session = await simulation_service.simulation_manager.set_status(db, session_id, SimulationStatus.RUNNING)
    return simulation_service.simulation_manager.status_view(session)


@router.post("/{session_id}/stop", summary="Stop event generation without deleting history")
async def stop(
    session_id: uuid.UUID,
    user=Depends(require_permission(Permission.MANAGE_SIMULATION)),
    db=Depends(get_db),
):
    session = await simulation_service.simulation_manager.set_status(db, session_id, SimulationStatus.STOPPED)
    return simulation_service.simulation_manager.status_view(session)


@router.post("/{session_id}/reset", summary="Stop and explicitly delete demo data for a session")
async def reset(
    session_id: uuid.UUID,
    confirm: bool = Query(default=False, description="Must be true to delete generated demo data"),
    user=Depends(require_permission(Permission.MANAGE_SIMULATION)),
    db=Depends(get_db),
):
    if not confirm:
        from app.core.exceptions import ValidationError

        raise ValidationError("Set confirm=true to delete generated demo data")
    return await simulation_service.simulation_manager.reset(db, session_id)


@router.get("", summary="List simulation sessions")
async def list_sessions(
    user=Depends(require_permission(Permission.RUN_SIMULATION)),
    db=Depends(get_db),
):
    from sqlalchemy import select

    rows = list(
        (
            await db.execute(
                select(SimulationSession)
                .where(SimulationSession.org_id == user.org_id)
                .order_by(SimulationSession.created_at.desc())
                .limit(50)
            )
        ).scalars()
    )
    return {
        "items": [simulation_service.simulation_manager.status_view(s) for s in rows],
        "max_workers": get_settings().SIMULATION_MAX_WORKERS,
    }
