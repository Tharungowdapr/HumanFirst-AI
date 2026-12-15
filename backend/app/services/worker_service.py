"""Worker profile queries and mutations. All tenant scoping happens here."""
from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.assessment import AIAssessment
from app.models.sensor import SensorReading
from app.models.worker import WorkerProfile
from app.schemas.worker import WorkerCreate, WorkerUpdate

async def list_workers(
    db: AsyncSession,
    org_id: uuid.UUID,
    *,
    page: int,
    page_size: int,
    department_id: uuid.UUID | None = None,
    activity: str | None = None,
    simulated: bool | None = None,
    search: str | None = None,
) -> tuple[list[dict], int]:
    """Return worker summaries with their latest assessment and sensor timestamp."""
    # Portable "latest row per worker": DISTINCT ON is PostgreSQL-only and on
    # SQLite silently degenerates into DISTINCT over every selected column,
    # which repeats a worker once per assessment. ROW_NUMBER works on both.
    ranked_assessments = (
        select(
            AIAssessment.worker_id.label("worker_id"),
            AIAssessment.activity_class.label("activity_class"),
            AIAssessment.risk_score.label("risk_score"),
            AIAssessment.risk_level.label("risk_level"),
            AIAssessment.data_quality.label("data_quality"),
            AIAssessment.assessed_at.label("assessed_at"),
            func.row_number()
            .over(
                partition_by=AIAssessment.worker_id,
                order_by=(AIAssessment.assessed_at.desc(), AIAssessment.id.desc()),
            )
            .label("assessment_rank"),
        ).subquery()
    )
    latest_assessment = (
        select(
            ranked_assessments.c.worker_id.label("worker_id"),
            ranked_assessments.c.activity_class.label("activity_class"),
            ranked_assessments.c.risk_score.label("risk_score"),
            ranked_assessments.c.risk_level.label("risk_level"),
            ranked_assessments.c.data_quality.label("data_quality"),
            ranked_assessments.c.assessed_at.label("assessed_at"),
        )
        .where(ranked_assessments.c.assessment_rank == 1)
        .subquery()
    )
    latest_sensor = (
        select(SensorReading.worker_id.label("worker_id"), func.max(SensorReading.timestamp).label("last_seen"))
        .group_by(SensorReading.worker_id)
        .subquery()
    )
    base = (
        select(
            WorkerProfile,
            latest_assessment.c.activity_class,
            latest_assessment.c.risk_score,
            latest_assessment.c.risk_level,
            latest_assessment.c.data_quality,
            latest_sensor.c.last_seen,
        )
        .outerjoin(latest_assessment, latest_assessment.c.worker_id == WorkerProfile.id)
        .outerjoin(latest_sensor, latest_sensor.c.worker_id == WorkerProfile.id)
        .where(WorkerProfile.org_id == org_id)
    )
    if department_id:
        base = base.where(WorkerProfile.dept_id == department_id)
    if simulated is not None:
        base = base.where(WorkerProfile.is_simulated == simulated)
    if search:
        pattern = f"%{search.strip()}%"
        base = base.where(
            (WorkerProfile.display_name.ilike(pattern)) | (WorkerProfile.employee_id.ilike(pattern))
        )
    total = len((await db.execute(base)).all())
    if activity:
        rows = [
            row
            for row in (await db.execute(base.order_by(WorkerProfile.display_name))).all()
            if (row.activity_class or "unknown") == activity
        ]
        total = len(rows)
        rows = rows[(page - 1) * page_size : (page - 1) * page_size + page_size]
    else:
        rows = list(
            (await db.execute(base.order_by(WorkerProfile.display_name).offset((page - 1) * page_size).limit(page_size))).all()
        )
    items = [
        {
            "id": w.id,
            "display_name": w.display_name,
            "employee_id": w.employee_id,
            "dept_id": w.dept_id,
            "is_simulated": w.is_simulated,
            "current_activity": activity_class or "unknown",
            "latest_risk_score": round(float(risk_score), 2) if risk_score is not None else None,
            "latest_risk_level": str(risk_level.value if hasattr(risk_level, "value") else risk_level)
            if risk_level is not None
            else None,
            "data_quality": str(dq.value if hasattr(dq, "value") else dq) if dq else "unknown",
            "last_seen": last_seen,
        }
        for w, activity_class, risk_score, risk_level, dq, last_seen in rows
    ]
    return items, total


async def get_worker(db: AsyncSession, org_id: uuid.UUID, worker_id: uuid.UUID) -> WorkerProfile:
    worker = await db.get(WorkerProfile, worker_id)
    if worker is None or worker.org_id != org_id:
        raise NotFoundError("Worker not found")
    return worker


def assert_worker_access(user, worker_id: uuid.UUID) -> None:
    """Workers may only request their own linked profile."""
    role = getattr(user.role, "value", user.role)
    if role == "worker" and str(getattr(user, "worker_id", None)) != str(worker_id):
        raise ForbiddenError("You may only access your own worker record", code="cross_worker_access")


async def create_worker(db: AsyncSession, org_id: uuid.UUID, payload: WorkerCreate) -> WorkerProfile:
    if payload.org_id != org_id:
        raise ForbiddenError("Cannot create workers in another organization")
    existing = await db.execute(
        select(WorkerProfile).where(
            WorkerProfile.org_id == org_id,
            WorkerProfile.employee_id == payload.employee_id,
        )
    ) if payload.employee_id else None
    if existing and existing.scalar_one_or_none():
        raise ConflictError("A worker with this employee ID already exists")
    worker = WorkerProfile(**payload.model_dump(exclude={"org_id"}), org_id=org_id)
    db.add(worker)
    await db.flush()
    return worker


async def update_worker(
    db: AsyncSession, org_id: uuid.UUID, worker_id: uuid.UUID, payload: WorkerUpdate
) -> WorkerProfile:
    worker = await get_worker(db, org_id, worker_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(worker, key, value)
    await db.flush()
    return worker


async def worker_detail(
    db: AsyncSession, org_id: uuid.UUID, worker_id: uuid.UUID
) -> dict:
    """Detailed worker view assembled from persisted records only."""
    worker = await get_worker(db, org_id, worker_id)
    assessments = list(
        (
            await db.execute(
                select(AIAssessment)
                .where(AIAssessment.worker_id == worker_id)
                .order_by(AIAssessment.assessed_at.desc())
                .limit(50)
            )
        ).scalars()
    )
    sensors = list(
        (
            await db.execute(
                select(SensorReading)
                .where(SensorReading.worker_id == worker_id)
                .order_by(SensorReading.timestamp.desc())
                .limit(200)
            )
        ).scalars()
    )
    return {
        "worker": worker,
        "latest_assessment": assessments[0] if assessments else None,
        "assessments": assessments,
        "sensors": sensors,
    }
