"""Settings and administration: configuration metadata, not raw secrets."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.dependencies import require_permission
from app.core.config import get_settings
from app.core.permissions import Permission
from app.db.session import check_db_health, get_db
from app.services import integration_service
from app.ws.manager import manager

router = APIRouter(tags=["settings", "admin"])


class SettingsUpdate(BaseModel):
    display_timezone: str | None = Field(default=None, max_length=64)
    dashboard_refresh_seconds: int | None = Field(default=None, ge=5, le=300)
    notification_preferences: dict[str, bool] | None = None


@router.get("/settings", summary="Non-secret application settings and capability metadata")
async def get_settings_view(user=Depends(require_permission(Permission.VIEW_SETTINGS)), db=Depends(get_db)):
    cfg = get_settings()
    from app.models.alert import Alert
    from app.models.organization import Organization

    org = await db.get(Organization, user.org_id)
    open_alerts = (
        await db.execute(select(func.count()).select_from(Alert).where(Alert.org_id == user.org_id, Alert.status == "open"))
    ).scalar_one()
    return {
        "application": {
            "environment": cfg.ENVIRONMENT,
            "version": cfg.APP_VERSION,
            "display_timezone": (org.settings_json or {}).get("timezone", "UTC") if org else "UTC",
            "dashboard_refresh_seconds": 15,
        },
        "simulation": {
            "enabled": cfg.SIMULATION_ENABLED,
            "max_workers": cfg.SIMULATION_MAX_WORKERS,
            "max_speed": cfg.SIMULATION_MAX_SPEED,
            "max_missing_rate": cfg.SIMULATION_MAX_MISSING_RATE,
        },
        "ai": integration_service.model_metadata(),
        "security": {
            "access_token_minutes": cfg.ACCESS_TOKEN_EXPIRE_MINUTES,
            "raw_secrets_exposed_to_browser": False,
            "cors_origins": cfg.CORS_ORIGINS,
        },
        "system": {
            "database": (await check_db_health())["status"],
            "websocket_connections": manager.connection_count,
            "open_alerts": int(open_alerts),
        },
        "integrations": integration_service.registry(),
        "secret_configuration_status": {
            "AUTH_SECRET_KEY": "configured" if cfg.AUTH_SECRET_KEY and "CHANGE" not in cfg.AUTH_SECRET_KEY else "placeholder",
            "EXTERNAL_PROVIDER_API_KEY": "configured" if __import__("os").getenv("EXTERNAL_PROVIDER_API_KEY") else "not_configured",
        },
    }


@router.patch("/settings", summary="Update safe organization display settings")
async def update_settings(
    payload: SettingsUpdate,
    user=Depends(require_permission(Permission.MANAGE_SETTINGS)),
    db=Depends(get_db),
):
    from app.core.audit import record_audit
    from app.models.organization import Organization

    org = await db.get(Organization, user.org_id)
    if org is None:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Organization not found")
    settings = dict(org.settings_json or {})
    changed = []
    if payload.display_timezone:
        settings["timezone"] = payload.display_timezone
        changed.append("timezone")
    if payload.dashboard_refresh_seconds:
        settings["dashboard_refresh_seconds"] = payload.dashboard_refresh_seconds
        changed.append("dashboard_refresh_seconds")
    if payload.notification_preferences:
        settings["notification_preferences"] = payload.notification_preferences
        changed.append("notification_preferences")
    org.settings_json = settings
    await record_audit(
        db,
        org_id=org.id,
        actor=user,
        action="settings.updated",
        resource_type="organization",
        resource_id=str(org.id),
        summary="Organization display settings changed",
        metadata={"fields": changed},
    )
    await db.commit()
    return {"updated": changed, "settings": settings}


@router.get("/admin/system-health", summary="Administrative system health and record counts")
async def system_health(user=Depends(require_permission(Permission.VIEW_SYSTEM_HEALTH)), db=Depends(get_db)):
    from app.models.assessment import AIAssessment
    from app.models.alert import Alert
    from app.models.sensor import SensorReading

    counts = {}
    for name, model in (("sensor_readings", SensorReading), ("assessments", AIAssessment), ("alerts", Alert)):
        counts[name] = int((await db.execute(select(func.count()).select_from(model))).scalar_one())
    return {
        "timestamp": datetime.now(timezone.utc),
        "database": (await check_db_health())["status"],
        "model": integration_service.model_metadata(),
        "websocket_connections": manager.connection_count,
        "record_counts": counts,
    }


@router.get("/admin/audit-logs", summary="Append-only audit history")
async def audit_logs(
    limit: int = 100,
    user=Depends(require_permission(Permission.VIEW_AUDIT_LOG)),
    db=Depends(get_db),
):
    from app.models.audit import AuditEvent

    rows = list(
        (
            await db.execute(
                select(AuditEvent)
                .where(AuditEvent.org_id == user.org_id)
                .order_by(AuditEvent.occurred_at.desc())
                .limit(min(limit, 500))
            )
        ).scalars()
    )
    return {
        "items": [
            {
                "id": str(r.id),
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "summary": r.summary,
                "occurred_at": r.occurred_at,
                "actor_id": str(r.actor_id) if r.actor_id else None,
            }
            for r in rows
        ]
    }
