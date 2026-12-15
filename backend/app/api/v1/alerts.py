"""Alert list, inspection and human-in-the-loop lifecycle."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import Pagination, pagination_params, require_permission
from app.core.permissions import Permission
from app.db.session import get_db
from app.schemas.alert import (
    AlertAcknowledgeRequest,
    AlertListResponse,
    AlertResolveRequest,
    AlertResponse,
)
from app.services import alert_service

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("", response_model=AlertListResponse, summary="List alerts with filters")
async def list_alerts(
    page: Pagination = Depends(pagination_params),
    severity: str | None = Query(default=None, pattern="^(info|warning|high|critical)$"),
    status: str | None = Query(default=None, pattern="^(open|acknowledged|resolved|dismissed)$"),
    worker_id: uuid.UUID | None = None,
    user=Depends(require_permission(Permission.VIEW_ALERTS)),
    db=Depends(get_db),
):
    rows, total, open_count = await alert_service.list_alerts(
        db, user.org_id, page=page.page, page_size=page.page_size,
        severity=severity, status=status, worker_id=worker_id,
    )
    return AlertListResponse(
        items=[AlertResponse.model_validate(r) for r in rows],
        total=total,
        open_count=open_count,
        page=page.page,
        page_size=page.page_size,
    )


@router.get("/{alert_id}", response_model=AlertResponse, summary="Inspect one alert")
async def get_alert(
    alert_id: uuid.UUID,
    user=Depends(require_permission(Permission.VIEW_ALERTS)),
    db=Depends(get_db),
):
    return await alert_service.get_alert(db, user.org_id, alert_id)


@router.post("/{alert_id}/acknowledge", response_model=AlertResponse, summary="Acknowledge an open alert")
async def acknowledge(
    alert_id: uuid.UUID,
    payload: AlertAcknowledgeRequest,
    user=Depends(require_permission(Permission.ACKNOWLEDGE_ALERTS)),
    db=Depends(get_db),
):
    alert = await alert_service.get_alert(db, user.org_id, alert_id)
    return await alert_service.acknowledge(db, alert, user, payload)


@router.post("/{alert_id}/resolve", response_model=AlertResponse, summary="Resolve or dismiss an alert")
async def resolve(
    alert_id: uuid.UUID,
    payload: AlertResolveRequest,
    user=Depends(require_permission(Permission.RESOLVE_ALERTS)),
    db=Depends(get_db),
):
    alert = await alert_service.get_alert(db, user.org_id, alert_id)
    return await alert_service.resolve(db, alert, user, payload)
