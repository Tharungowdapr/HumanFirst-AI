"""HumanFirst AI FastAPI application entry point."""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.ai.model_loader import ModelLoader
from app.api.error_handlers import register_error_handlers
from app.api.v1 import (
    alerts,
    analytics,
    auth,
    devices,
    health,
    realtime,
    scheduling,
    sensor_data,
    settings,
    simulation,
    workers,
)
from app.bootstrap import ensure_bootstrap
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import dispose_engine
from app.services.simulation_service import SimulationStatus, simulation_manager

configure_logging()
logger = logging.getLogger("humanfirst")


@asynccontextmanager
async def lifespan(app: FastAPI):
    cfg = get_settings()
    logger.info("Starting %s v%s (%s)", cfg.APP_NAME, cfg.APP_VERSION, cfg.ENVIRONMENT)
    try:
        await ensure_bootstrap()
    except Exception:
        logger.exception("Database bootstrap failed")
        raise

    # Load the exported PAMAP2 classifier eagerly so readiness reflects the
    # real inference state. Failure is non-fatal: inference falls back to an
    # explicitly labelled, low-confidence heuristic.
    model_file = Path(cfg.MODEL_PATH)
    try:
        loaded = await asyncio.to_thread(
            ModelLoader().load_model,
            model_file,
            model_file.parent / "label_encoder.joblib",
            model_file.parent.parent / "data" / "processed" / "feature_names.json",
            model_file.parent / "feature_pipeline.joblib",
        )
        if loaded:
            logger.info("Activity model preloaded: %s", ModelLoader().get_model_metadata())
        else:
            logger.warning("Activity model not preloaded; inference will use labelled fallback")
    except Exception:
        logger.exception("Activity model preload failed; continuing with labelled fallback")

    yield
    for session_id, run in list(simulation_manager.runs.items()):
        run.stop_event.set()
        if run.task:
            run.task.cancel()
    await dispose_engine()
    logger.info("Shutdown complete")


app = FastAPI(
    title="HumanFirst AI API",
    description=(
        "Industry 5.0 worker-wellbeing decision support. All activity classifications come from "
        "a PAMAP2-trained model or a clearly labelled low-confidence fallback. Risk scores are "
        "heuristic operational indicators, not clinical predictions."
    ),
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

cfg = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cfg.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

register_error_handlers(app)


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:16]}"
    request.state.request_id = request_id
    started = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        logger.exception(
            "request_failed route=%s method=%s request_id=%s",
            request.url.path,
            request.method,
            request_id,
        )
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "An unexpected error occurred"}},
            headers={"X-Request-ID": request_id},
        )
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    logger.info(
        "request_completed method=%s route=%s status=%s duration_ms=%s request_id=%s",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
        request_id,
    )
    return response


app.include_router(health.router)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(workers.router, prefix="/api/v1")
app.include_router(sensor_data.router, prefix="/api/v1")
app.include_router(analytics.router, prefix="/api/v1")
app.include_router(alerts.router, prefix="/api/v1")
app.include_router(simulation.router, prefix="/api/v1")
app.include_router(scheduling.router, prefix="/api/v1")
app.include_router(devices.router, prefix="/api/v1")
app.include_router(settings.router, prefix="/api/v1")
app.include_router(realtime.router, prefix="/api/v1")


@app.get("/", include_in_schema=False)
async def root():
    return {
        "name": cfg.APP_NAME,
        "version": cfg.APP_VERSION,
        "docs": "/docs",
        "health": "/health/ready",
        "disclaimer": "Decision support only. Not a medical device.",
    }
