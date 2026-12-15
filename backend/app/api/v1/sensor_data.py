"""Sensor ingestion, history and activity endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import Pagination, get_current_user, pagination_params
from app.core.permissions import Permission, Role
from app.db.session import get_db
from app.models.sensor import ActivitySegment, SensorReading
from app.models.user import User
from app.schemas.sensor import BatchSensorIngestion, SensorReadingResponse
from app.services import sensor_service, worker_service

router = APIRouter(tags=["sensor-data"])


@router.post("/sensor-data/batch", summary="Ingest a validated batch of sensor readings")
async def ingest(
    payload: BatchSensorIngestion,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    role = getattr(user.role, "value", user.role)
    if role not in {Role.ADMIN.value, Role.OPERATOR.value, Role.WORKER.value}:
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError("Your role cannot ingest sensor data")
    readings = [r.model_copy(update={"source": r.source}) for r in payload.readings]
    return await sensor_service.ingest_batch(
        db,
        user.org_id,
        readings,
        is_simulated=False,
        run_inference=payload.run_inference,
    )


@router.get("/workers/{worker_id}/sensor-data", response_model=list[SensorReadingResponse])
async def sensor_history(
    worker_id: uuid.UUID,
    hours: int = Query(default=1, ge=1, le=168),
    metric_type: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=500, ge=1, le=2000),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    worker_service.assert_worker_access(user, worker_id)
    await worker_service.get_worker(db, user.org_id, worker_id)
    q = select(SensorReading).where(
        SensorReading.worker_id == worker_id,
        SensorReading.timestamp >= datetime.now(timezone.utc) - timedelta(hours=hours),
    )
    if metric_type:
        q = q.where(SensorReading.metric_type == metric_type)
    rows = list(
        (await db.execute(q.order_by(SensorReading.timestamp.desc()).limit(limit))).scalars()
    )
    return rows


@router.get("/workers/{worker_id}/activity", summary="Activity classification history for a worker")
async def activity_history(
    worker_id: uuid.UUID,
    hours: int = Query(default=4, ge=1, le=168),
    limit: int = Query(default=200, ge=1, le=1000),
    user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    worker_service.assert_worker_access(user, worker_id)
    await worker_service.get_worker(db, user.org_id, worker_id)
    rows = list(
        (
            await db.execute(
                select(ActivitySegment)
                .where(
                    ActivitySegment.worker_id == worker_id,
                    ActivitySegment.start_time >= datetime.now(timezone.utc) - timedelta(hours=hours),
                )
                .order_by(ActivitySegment.start_time.desc())
                .limit(limit)
            )
        ).scalars()
    )
    return {
        "items": [
            {
                "id": str(r.id),
                "worker_id": str(r.worker_id),
                "start_time": r.start_time,
                "end_time": r.end_time,
                "activity_class": r.activity_class,
                "confidence": r.confidence,
                "model_version": r.model_version,
                "is_simulated": r.is_simulated,
            }
            for r in rows
        ]
    }
