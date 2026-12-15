"""Alert lifecycle with audit-preserving acknowledgement and resolution."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import record_audit
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.models.alert import Alert, AlertAcknowledgement, AlertStatus
from app.models.user import User
from app.schemas.alert import AlertAcknowledgeRequest, AlertResolveRequest

from app.core.permissions import Role


def _ensure_org(alert: Alert, org_id: uuid.UUID) -> None:
    if alert.org_id != org_id:
        raise NotFoundError("Alert not found")


def _ensure_can_write(user: User, alert: Alert) -> None:
    role = getattr(user.role, "value", user.role)
    if role not in {Role.ADMIN.value, Role.SUPERVISOR.value, Role.OPERATOR.value}:
        raise ForbiddenError("Your role cannot change alert status")
    if role == Role.SUPERVISOR.value and alert.is_simulated is False and False:
        raise ForbiddenError("Restricted alert")


async def list_alerts(
    db: AsyncSession,
    org_id: uuid.UUID,
    *,
    page: int,
    page_size: int,
    severity: str | None = None,
    status: str | None = None,
    worker_id: uuid.UUID | None = None,
) -> tuple[list[Alert], int, int]:
    base = select(Alert).where(Alert.org_id == org_id)
    if severity:
        base = base.where(Alert.severity == severity)
    if status:
        base = base.where(Alert.status == status)
    if worker_id:
        base = base.where(Alert.worker_id == worker_id)
    rows = list((await db.execute(base.order_by(Alert.triggered_at.desc()))).scalars())
    open_count = len([a for a in rows if a.status == AlertStatus.OPEN])
    total = len(rows)
    return rows[(page - 1) * page_size : page * page_size], total, open_count


async def get_alert(db: AsyncSession, org_id: uuid.UUID, alert_id: uuid.UUID) -> Alert:
    alert = await db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError("Alert not found")
    _ensure_org(alert, org_id)
    return alert


async def acknowledge(
    db: AsyncSession, alert: Alert, user: User, payload: AlertAcknowledgeRequest
) -> Alert:
    _ensure_can_write(user, alert)
    if alert.status != AlertStatus.OPEN:
        raise ConflictError("Only open alerts can be acknowledged")
    now = datetime.now(timezone.utc)
    alert.status = AlertStatus.ACKNOWLEDGED
    db.add(
        AlertAcknowledgement(
            alert_id=alert.id,
            acknowledged_by=user.id,
            acknowledged_at=now,
            note=payload.note,
            action_taken=payload.action_taken,
        )
    )
    await record_audit(
        db,
        org_id=alert.org_id,
        actor=user,
        action="alert.acknowledged",
        resource_type="alert",
        resource_id=str(alert.id),
        summary="Supervisor acknowledged an operational alert",
        metadata={"severity": alert.severity.value},
    )
    return alert


async def resolve(
    db: AsyncSession, alert: Alert, user: User, payload: AlertResolveRequest
) -> Alert:
    _ensure_can_write(user, alert)
    if alert.status == AlertStatus.RESOLVED:
        raise ConflictError("Alert is already resolved")
    now = datetime.now(timezone.utc)
    alert.status = AlertStatus.DISMISSED if payload.dismiss else AlertStatus.RESOLVED
    alert.resolved_at = now
    alert.resolved_by = user.id
    alert.resolution_note = payload.resolution_note
    await record_audit(
        db,
        org_id=alert.org_id,
        actor=user,
        action="alert.resolved" if not payload.dismiss else "alert.dismissed",
        resource_type="alert",
        resource_id=str(alert.id),
        summary="Alert resolution recorded by an authorized reviewer",
    )
    return alert
