"""Liveness and readiness probes (no secrets or infrastructure details)."""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.ai.model_loader import ModelLoader
from app.core.config import get_settings
from app.db.session import check_db_health

router = APIRouter(tags=["health"])


@router.get("/health/live", summary="Process liveness")
async def live():
    return {"status": "ok"}


@router.get("/health/ready", summary="Dependency readiness")
async def ready():
    cfg = get_settings()
    db = await check_db_health()
    model = ModelLoader().get_model_metadata()
    healthy = db.get("status") == "healthy"
    body = {
        "status": "ready" if healthy else "degraded",
        "app_name": cfg.APP_NAME,
        "version": cfg.APP_VERSION,
        "environment": cfg.ENVIRONMENT,
        "database": db["status"],
        "model_loaded": bool(model.get("loaded")),
        "model_version": model.get("model_version", "unknown"),
    }
    return JSONResponse(status_code=200 if healthy else 503, content=body)
