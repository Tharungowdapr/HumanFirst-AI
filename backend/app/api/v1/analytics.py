"""Dashboard analytics; all numbers are computed from persisted rows."""
from __future__ import annotations

import csv
import io
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.api.dependencies import require_permission
from app.core.permissions import Permission
from app.db.session import get_db
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview", summary="Workforce overview KPIs")
async def overview(
    hours: int | None = Query(default=24, ge=1, le=720),
    user=Depends(require_permission(Permission.VIEW_ANALYTICS)),
    db=Depends(get_db),
):
    return await analytics_service.overview(db, user.org_id, hours)


@router.get("/workforce", summary="Workforce, department and trend analytics")
async def workforce(
    hours: int | None = Query(default=24, ge=1, le=720),
    user=Depends(require_permission(Permission.VIEW_ANALYTICS)),
    db=Depends(get_db),
):
    return {
        "overview": await analytics_service.overview(db, user.org_id, hours),
        "departments": await analytics_service.department_workload(db, user.org_id, hours),
        "trend": await analytics_service.workload_trend(db, user.org_id, hours),
        "risk_levels": await analytics_service.risk_counts(db, user.org_id, hours),
        "alerts": await analytics_service.alert_summary(db, user.org_id, hours),
        "breaks": await analytics_service.break_summary(db, user.org_id, hours),
    }


@router.get("/activity", summary="Activity distribution over a time window")
async def activity(
    hours: int | None = Query(default=24, ge=1, le=720),
    user=Depends(require_permission(Permission.VIEW_ANALYTICS)),
    db=Depends(get_db),
):
    return await analytics_service.activity_distribution(db, user.org_id, hours)


@router.get("/data-quality", summary="Telemetry quality metrics")
async def data_quality(
    hours: int | None = Query(default=24, ge=1, le=720),
    user=Depends(require_permission(Permission.VIEW_ANALYTICS)),
    db=Depends(get_db),
):
    return await analytics_service.data_quality(db, user.org_id, hours)


@router.get("/recent-events", summary="Recent persisted AI assessments")
async def recent_events(
    limit: int = Query(default=20, ge=1, le=100),
    user=Depends(require_permission(Permission.VIEW_ANALYTICS)),
    db=Depends(get_db),
):
    return {"items": await analytics_service.recent_events(db, user.org_id, limit)}


@router.get("/export.csv", summary="Export recent assessments as CSV")
async def export_csv(
    hours: int = Query(default=24, ge=1, le=720),
    user=Depends(require_permission(Permission.VIEW_ANALYTICS)),
    db=Depends(get_db),
):
    from app.models.assessment import AIAssessment
    from app.models.worker import WorkerProfile
    from sqlalchemy import select

    rows = list(
        (
            await db.execute(
                select(AIAssessment)
                .join(WorkerProfile, WorkerProfile.id == AIAssessment.worker_id)
                .where(
                    WorkerProfile.org_id == user.org_id,
                    AIAssessment.assessed_at >= datetime.now(timezone.utc) - __import__("datetime").timedelta(hours=hours),
                )
                .order_by(AIAssessment.assessed_at.desc())
                .limit(10000)
            )
        ).scalars()
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["assessment_id", "worker_id", "assessed_at", "activity", "risk_score", "risk_level", "data_quality", "is_simulated"]
    )
    for a in rows:
        writer.writerow(
            [
                str(a.id), str(a.worker_id), a.assessed_at.isoformat(), a.activity_class, a.risk_score,
                a.risk_level.value if hasattr(a.risk_level, "value") else str(a.risk_level), a.data_quality, a.is_simulated,
            ]
        )
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="humanfirst-assessments.csv"'},
    )
