"""Device registry and integration adapter status."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select

from app.api.dependencies import require_permission
from app.core.audit import record_audit
from app.core.permissions import Permission
from app.db.session import get_db
from app.models.device import Device
from app.schemas.device import DeviceCreate, DeviceResponse, IntegrationTestResult
from app.services import integration_service

router = APIRouter(tags=["devices"])


@router.get("/devices", response_model=list[DeviceResponse])
async def list_devices(
    simulated: bool | None = None,
    user=Depends(require_permission(Permission.VIEW_SENSOR_DATA)),
    db=Depends(get_db),
):
    q = select(Device).where(Device.org_id == user.org_id)
    if simulated is not None:
        q = q.where(Device.is_simulated == simulated)
    return list((await db.execute(q.order_by(Device.created_at.desc()).limit(500))).scalars())


@router.post("/devices", response_model=DeviceResponse, status_code=201)
async def create_device(
    payload: DeviceCreate,
    user=Depends(require_permission(Permission.MANAGE_DEVICES)),
    db=Depends(get_db),
):
    if payload.org_id != user.org_id:
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError("Cannot register devices in another organization")
    device = Device(**payload.model_dump(), org_id=user.org_id, connection_status="unknown")
    db.add(device)
    await record_audit(
        db,
        org_id=user.org_id,
        actor=user,
        action="device.registered",
        resource_type="device",
        resource_id=str(device.id),
        summary="Device registry entry created",
    )
    await db.flush()
    return device


@router.get("/integrations", summary="Integration registry with capability labels")
async def integrations(user=Depends(require_permission(Permission.VIEW_SETTINGS))):
    return {"items": integration_service.registry()}


@router.post("/integrations/{provider}/test", response_model=IntegrationTestResult)
async def test_integration(
    provider: str,
    user=Depends(require_permission(Permission.MANAGE_INTEGRATIONS)),
    db=Depends(get_db),
):
    result = integration_service.test_adapter(provider)
    await record_audit(
        db,
        org_id=user.org_id,
        actor=user,
        action="integration.tested",
        resource_type="integration",
        resource_id=provider,
        summary="Integration readiness checked (no arbitrary URL fetched)",
        metadata={"success": result["success"]},
    )
    return result
