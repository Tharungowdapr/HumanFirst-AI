"""Shifts, tasks and human-approved recommendation workflow."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.api.dependencies import Pagination, pagination_params, require_permission
from app.core.audit import record_audit
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.assessment import Recommendation, RecommendationStatus
from app.models.worker import Shift, TaskAssignment, TaskDefinition, WorkerProfile
from app.schemas.scheduling import (
    RecommendationApprovalRequest,
    RecommendationResponse,
    ShiftResponse,
)
from app.services import recommendation_service

router = APIRouter(prefix="/scheduling", tags=["scheduling"])


@router.get("/shifts", response_model=list[ShiftResponse])
async def shifts(user=Depends(require_permission(Permission.VIEW_RECOMMENDATIONS)), db=Depends(get_db)):
    return list(
        (
            await db.execute(
                select(Shift).where(Shift.org_id == user.org_id).order_by(Shift.name)
            )
        ).scalars()
    )


@router.get("/tasks", summary="Task definitions and demand levels")
async def tasks(user=Depends(require_permission(Permission.VIEW_RECOMMENDATIONS)), db=Depends(get_db)):
    rows = list(
        (
            await db.execute(
                select(TaskDefinition).where(TaskDefinition.org_id == user.org_id).order_by(TaskDefinition.name)
            )
        ).scalars()
    )
    return {
        "items": [
            {
                "id": str(t.id),
                "name": t.name,
                "physical_demand_level": t.physical_demand_level.value
                if hasattr(t.physical_demand_level, "value")
                else str(t.physical_demand_level),
                "required_skills": t.required_skills or [],
            }
            for t in rows
        ]
    }


@router.get("/assignments", summary="Current task assignments")
async def assignments(user=Depends(require_permission(Permission.VIEW_RECOMMENDATIONS)), db=Depends(get_db)):
    rows = list(
        (
            await db.execute(
                select(TaskAssignment, WorkerProfile.display_name, TaskDefinition.name)
                .join(WorkerProfile, WorkerProfile.id == TaskAssignment.worker_id)
                .join(TaskDefinition, TaskDefinition.id == TaskAssignment.task_def_id)
                .where(WorkerProfile.org_id == user.org_id)
                .order_by(TaskAssignment.assigned_at.desc())
                .limit(200)
            )
        ).all()
    )
    return {
        "items": [
            {
                "id": str(a.id),
                "worker_id": str(a.worker_id),
                "worker_name": name,
                "task": task,
                "status": a.status.value if hasattr(a.status, "value") else str(a.status),
                "assigned_at": a.assigned_at,
            }
            for a, name, task in rows
        ]
    }


@router.get("/recommendations", summary="List proposals awaiting human review")
async def recommendations(
    page: Pagination = Depends(pagination_params),
    status: str | None = Query(default=None, pattern="^(pending|approved|rejected|expired)$"),
    user=Depends(require_permission(Permission.VIEW_RECOMMENDATIONS)),
    db=Depends(get_db),
):
    q = select(Recommendation).where(Recommendation.org_id == user.org_id)
    if status:
        q = q.where(Recommendation.status == status)
    rows = list((await db.execute(q.order_by(Recommendation.created_at.desc()))).scalars())
    return {
        "items": [RecommendationResponse.model_validate(r).model_dump(mode="json") for r in rows[(page.page - 1) * page.page_size : page.page * page.page_size]],
        "total": len(rows),
        "pending_count": len([r for r in rows if r.status == RecommendationStatus.PENDING]),
        "page": page.page,
        "page_size": page.page_size,
    }


async def _decide(
    db, recommendation_id: uuid.UUID, user, payload: RecommendationApprovalRequest, approved: bool
):
    if payload.approved is not None and payload.approved != approved:
        raise ValidationError("Body 'approved' conflicts with the approval or reject endpoint")
    rec = await db.get(Recommendation, recommendation_id)
    if rec is None or rec.org_id != user.org_id:
        raise NotFoundError("Recommendation not found")
    if rec.status != RecommendationStatus.PENDING:
        raise ConflictError("This proposal has already been reviewed")
    role = getattr(user.role, "value", user.role)
    if role not in {"admin", "supervisor"}:
        raise ForbiddenError("Only supervisors and administrators can review proposals")
    result = await recommendation_service.decide_recommendation(
        recommendation=rec, approved=approved, review_note=payload.review_note, reviewer_id=user.id
    )
    await record_audit(
        db,
        org_id=rec.org_id,
        actor=user,
        action="recommendation.approved" if approved else "recommendation.rejected",
        resource_type="recommendation",
        resource_id=str(rec.id),
        summary="Human decision recorded on an AI proposal",
        metadata={"type": rec.recommendation_type.value, "worker_id": str(rec.worker_id)},
    )
    await db.commit()
    return result


@router.post("/recommendations/{recommendation_id}/approve", summary="Approve a proposal")
async def approve(
    recommendation_id: uuid.UUID,
    payload: RecommendationApprovalRequest,
    user=Depends(require_permission(Permission.APPROVE_RECOMMENDATIONS)),
    db=Depends(get_db),
):
    return await _decide(db, recommendation_id, user, payload, True)


@router.post("/recommendations/{recommendation_id}/reject", summary="Reject a proposal")
async def reject(
    recommendation_id: uuid.UUID,
    payload: RecommendationApprovalRequest,
    user=Depends(require_permission(Permission.APPROVE_RECOMMENDATIONS)),
    db=Depends(get_db),
):
    return await _decide(db, recommendation_id, user, payload, False)
