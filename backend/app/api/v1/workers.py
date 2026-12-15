"""Worker directory and individual worker records."""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Pagination, get_current_user, pagination_params, require_permission
from app.core.permissions import Permission, Role
from app.db.session import get_db
from app.models.organization import Department
from app.models.user import User
from app.schemas.worker import WorkerCreate, WorkerListResponse, WorkerResponse, WorkerSummary
from app.services import worker_service

router = APIRouter(prefix="/workers", tags=["workers"])


@router.get("", response_model=WorkerListResponse, summary="List workers with server-side filters")
async def list_workers(
    page: Pagination = Depends(pagination_params),
    department_id: uuid.UUID | None = None,
    activity: str | None = None,
    simulated: bool | None = None,
    search: str | None = Query(default=None, max_length=100),
    user: User = Depends(require_permission(Permission.VIEW_ALL_WORKERS)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await worker_service.list_workers(
        db,
        user.org_id,
        page=page.page,
        page_size=page.page_size,
        department_id=department_id,
        activity=activity,
        simulated=simulated,
        search=search,
    )
    return WorkerListResponse(items=[WorkerSummary(**item) for item in items], total=total, page=page.page, page_size=page.page_size)


@router.get("/departments", summary="List departments in the caller's organization")
async def departments(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    from sqlalchemy import select

    rows = list(
        (
            await db.execute(
                select(Department).where(Department.org_id == user.org_id).order_by(Department.name)
            )
        ).scalars()
    )
    return {"items": [{"id": str(d.id), "name": d.name} for d in rows]}


@router.post("", response_model=WorkerResponse, status_code=201, summary="Create a worker profile")
async def create_worker(
    payload: WorkerCreate,
    user: User = Depends(require_permission(Permission.MANAGE_WORKERS)),
    db: AsyncSession = Depends(get_db),
):
    worker = await worker_service.create_worker(db, user.org_id, payload)
    return worker


@router.get("/{worker_id}", summary="Worker profile with recent assessments and telemetry")
async def get_worker(
    worker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    worker_service.assert_worker_access(user, worker_id)
    detail = await worker_service.worker_detail(db, user.org_id, worker_id)
    return {
        "worker": WorkerResponse.model_validate(detail["worker"]).model_dump(mode="json"),
        "latest_assessment": _assessment(detail["latest_assessment"]),
        "assessments": [_assessment(a) for a in detail["assessments"]],
        "sensors": [
            {
                "timestamp": s.timestamp,
                "metric_type": s.metric_type,
                "value": s.value,
                "quality_score": s.quality_score,
                "is_simulated": s.is_simulated,
            }
            for s in detail["sensors"]
        ],
        "source_label": "SIMULATED DATA" if detail["worker"].is_simulated else "REAL/DATA ADAPTER",
    }


@router.get("/{worker_id}/history", summary="Breaks, alerts and proposals for one worker")
async def worker_history(
    worker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import select

    from app.models.alert import Alert
    from app.models.assessment import Recommendation
    from app.models.worker import BreakRecord

    worker_service.assert_worker_access(user, worker_id)
    await worker_service.get_worker(db, user.org_id, worker_id)
    breaks = list(
        (
            await db.execute(
                select(BreakRecord)
                .where(BreakRecord.worker_id == worker_id)
                .order_by(BreakRecord.started_at.desc())
                .limit(100)
            )
        ).scalars()
    )
    alerts = list(
        (
            await db.execute(
                select(Alert)
                .where(Alert.worker_id == worker_id, Alert.org_id == user.org_id)
                .order_by(Alert.triggered_at.desc())
                .limit(100)
            )
        ).scalars()
    )
    recs = list(
        (
            await db.execute(
                select(Recommendation)
                .where(Recommendation.worker_id == worker_id, Recommendation.org_id == user.org_id)
                .order_by(Recommendation.created_at.desc())
                .limit(100)
            )
        ).scalars()
    )
    return {
        "breaks": [
            {
                "id": str(b.id),
                "started_at": b.started_at,
                "ended_at": b.ended_at,
                "break_type": b.break_type,
                "source": b.source,
            }
            for b in breaks
        ],
        "alerts": [
            {
                "id": str(a.id),
                "title": a.title,
                "severity": a.severity.value if hasattr(a.severity, "value") else str(a.severity),
                "status": a.status.value if hasattr(a.status, "value") else str(a.status),
                "triggered_at": a.triggered_at,
                "is_simulated": a.is_simulated,
            }
            for a in alerts
        ],
        "recommendations": [
            {
                "id": str(r.id),
                "title": r.title,
                "status": r.status.value if hasattr(r.status, "value") else str(r.status),
                "priority": r.priority,
                "created_at": r.created_at,
            }
            for r in recs
        ],
    }


@router.patch("/{worker_id}", response_model=WorkerResponse, summary="Update a worker profile")
async def update_worker(
    worker_id: uuid.UUID,
    payload: __import__("app.schemas.worker", fromlist=["WorkerUpdate"]).WorkerUpdate,
    user: User = Depends(require_permission(Permission.MANAGE_WORKERS)),
    db: AsyncSession = Depends(get_db),
):
    return await worker_service.update_worker(db, user.org_id, worker_id, payload)


def _assessment(a) -> dict[str, Any] | None:
    if a is None:
        return None
    return {
        "id": str(a.id),
        "assessed_at": a.assessed_at,
        "activity_class": a.activity_class,
        "activity_confidence": a.activity_confidence,
        "risk_score": a.risk_score,
        "risk_level": a.risk_level.value if hasattr(a.risk_level, "value") else str(a.risk_level),
        "data_quality": a.data_quality,
        "model_version": a.model_version,
        "reason_codes": a.reason_codes or [],
        "explanation": a.explanation_json or {},
        "is_simulated": a.is_simulated,
    }
