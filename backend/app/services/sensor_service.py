"""Sensor ingestion → persistence → feature extraction → inference → decisions.

This is the single processing path used by device ingestion and the simulator.
"""
from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.feature_pipeline import DataQuality, FeaturePipeline
from app.ai.inference_service import InferenceService
from app.ai.risk_engine import RiskEngine
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models.alert import Alert, AlertSeverity, AlertStatus
from app.models.assessment import (
    AIAssessment,
    Recommendation,
    RecommendationStatus,
    RecommendationType,
    RiskLevel,
)
from app.models.device import Device
from app.models.sensor import ActivitySegment, SensorReading
from app.models.worker import BreakRecord, WorkerProfile
from app.schemas.sensor import SensorReadingCreate
from app.services import recommendation_service
from app.ws.manager import EventEnvelope, manager

SUPPORTED_METRICS = {
    "imu_hand_acc1_x", "imu_hand_acc1_y", "imu_hand_acc1_z",
    "imu_hand_gyro_x", "imu_hand_gyro_y", "imu_hand_gyro_z",
    "imu_chest_acc1_x", "imu_chest_acc1_y", "imu_chest_acc1_z",
    "heart_rate",
}

_model_loader = None
_inference: InferenceService | None = None
_risk_engine = RiskEngine()
_feature_pipeline = FeaturePipeline()


def get_inference_service() -> InferenceService:
    global _inference, _model_loader
    if _inference is None:
        from app.ai.model_loader import ModelLoader

        _model_loader = ModelLoader()
        _model_loader.load_model()
        _inference = InferenceService(model_loader=_model_loader, feature_pipeline=_feature_pipeline)
    return _inference


def reset_inference_service() -> None:
    """Testing helper: force a fresh loader (e.g. after a model artifact changes)."""
    global _inference, _model_loader
    _inference = None
    _model_loader = None


async def _persist_readings(
    db: AsyncSession,
    readings: list[SensorReadingCreate],
    org_id: uuid.UUID,
    is_simulated: bool,
) -> tuple[list[SensorReading], set[uuid.UUID]]:
    """Insert readings with idempotent deduplication on (worker, timestamp, metric)."""
    cfg = get_settings()
    if len(readings) > cfg.SENSOR_BATCH_MAX:
        raise ValidationError(f"Batch exceeds maximum of {cfg.SENSOR_BATCH_MAX} readings")

    keys = [(r.worker_id, r.timestamp, r.metric_type) for r in readings]
    for r in readings:
        if r.metric_type not in SUPPORTED_METRICS:
            raise ValidationError(f"Unsupported metric_type: {r.metric_type}")
        if not (-1e6 <= r.value <= 1e6):
            raise ValidationError("Sensor value out of supported range")
        if r.timestamp.tzinfo is None:
            raise ValidationError("Sensor timestamps must include a timezone")

    existing: set[tuple[Any, Any, str]] = set()
    worker_ids = {r.worker_id for r in readings}
    if worker_ids:
        rows = await db.execute(
            select(SensorReading.worker_id, SensorReading.timestamp, SensorReading.metric_type).where(
                SensorReading.worker_id.in_(worker_ids)
            )
        )
        existing = {(row[0], row[1], row[2]) for row in rows.all()}

    created: list[SensorReading] = []
    for r in readings:
        key = (r.worker_id, r.timestamp, r.metric_type)
        if key in existing:
            continue
        reading = SensorReading(
            worker_id=r.worker_id,
            device_id=r.device_id,
            timestamp=r.timestamp,
            metric_type=r.metric_type,
            value=float(r.value),
            unit=r.unit,
            quality_score=r.quality_score,
            is_simulated=is_simulated or r.is_simulated,
            source=r.source,
            session_id=r.session_id,
        )
        db.add(reading)
        created.append(reading)
        existing.add(key)
    if created:
        await db.flush()
    return created, worker_ids


async def _window_for_worker(
    db: AsyncSession, worker_id: uuid.UUID, limit: int = 200
) -> list[dict[str, Any]]:
    rows = list(
        (
            await db.execute(
                select(SensorReading)
                .where(SensorReading.worker_id == worker_id)
                .order_by(SensorReading.timestamp.desc())
                .limit(limit)
            )
        ).scalars()
    )
    result: list[dict[str, Any]] = []
    for reading in reversed(rows):
        timestamp = reading.timestamp
        if timestamp is not None and timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        result.append(
            {
                "timestamp": timestamp,
                "metric_type": reading.metric_type,
                "value": reading.value,
                "quality_score": reading.quality_score,
            }
        )
    return result


async def _sustained_high_minutes(
    db: AsyncSession, worker_id: uuid.UUID, activity: str, now: datetime, interval_seconds: float
) -> float:
    if activity not in RiskEngine.HIGH_INTENSITY_ACTIVITIES | RiskEngine.MODERATE_ACTIVITIES:
        return 0.0
    recent = list(
        (
            await db.execute(
                select(AIAssessment.assessed_at)
                .where(
                    AIAssessment.worker_id == worker_id,
                    AIAssessment.assessed_at >= now - timedelta(minutes=30),
                )
                .order_by(AIAssessment.assessed_at.desc())
                .limit(120)
            )
        ).scalars()
    )
    return round(len(recent) * interval_seconds / 60.0, 2)


async def _minutes_since_break(db: AsyncSession, worker_id: uuid.UUID, now: datetime) -> float | None:
    latest = (
        await db.execute(
            select(BreakRecord)
            .where(BreakRecord.worker_id == worker_id)
            .order_by(BreakRecord.started_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest is None:
        return None
    return round((now - latest.started_at).total_seconds() / 60.0, 2)


async def process_window(
    db: AsyncSession,
    org_id: uuid.UUID,
    worker_id: uuid.UUID,
    *,
    is_simulated: bool,
    session_id: uuid.UUID | None,
    interval_seconds: float = 1.0,
    publish: bool = True,
) -> dict[str, Any] | None:
    """Classify the most recent window, score heuristics and persist decisions."""
    worker = await db.get(WorkerProfile, worker_id)
    if worker is None:
        raise NotFoundError("Worker not found for ingested reading")
    readings = await _window_for_worker(db, worker_id)
    if not readings:
        return None

    service = get_inference_service()
    prediction = service.classify_activity(readings)
    now = datetime.now(timezone.utc)
    sustained = await _sustained_high_minutes(db, worker_id, prediction.activity_class, now, interval_seconds)
    risk = _risk_engine.evaluate(
        prediction.feature_result.features if prediction.feature_result else {},
        prediction.activity_class,
        prediction.data_quality,
        sustained_high_minutes=sustained,
    )

    explanation = {
        "observed_measurements": {
            "heart_rate_mean_bpm": prediction.feature_result.features.get("heart_rate__mean")
            if prediction.feature_result
            else None,
            "acceleration_energy": prediction.feature_result.features.get("imu_hand_acc1_x__energy")
            if prediction.feature_result
            else None,
        },
        "derived_features": {
            "sustained_activity_minutes": sustained,
            "completeness_ratio": prediction.feature_result.completeness_ratio
            if prediction.feature_result
            else 0.0,
            "missing_channels": prediction.feature_result.missing_channels
            if prediction.feature_result
            else [],
        },
        "model_prediction": {
            "activity_class": prediction.activity_class,
            "confidence": prediction.confidence,
            "model_version": prediction.model_version,
            "probabilities": prediction.probabilities,
            "is_confident": prediction.is_confident,
        },
        "rule_indicators": risk.triggered_rules,
        "recommended_actions": [],
        "disclaimer": risk.disclaimer,
    }

    assessment = AIAssessment(
        org_id=org_id,
        worker_id=worker_id,
        assessed_at=now,
        activity_class=prediction.activity_class,
        activity_confidence=prediction.confidence,
        risk_score=risk.risk_score,
        risk_level=risk.risk_level,
        data_quality=prediction.data_quality.value,
        model_version=f"{prediction.model_version}|{risk.model_version}",
        reason_codes=list(risk.reason_codes),
        explanation_json=explanation,
        is_simulated=is_simulated,
        session_id=session_id,
    )
    db.add(assessment)
    await db.flush()

    first_ts = readings[0]["timestamp"]
    last_ts = readings[-1]["timestamp"]
    segment = ActivitySegment(
        worker_id=worker_id,
        start_time=first_ts,
        end_time=last_ts,
        activity_class=prediction.activity_class,
        confidence=prediction.confidence,
        model_version=prediction.model_version,
        is_simulated=is_simulated,
        feature_window_id=f"win_{assessment.id.hex[:12]}",
    )
    db.add(segment)

    minutes_since_break = await _minutes_since_break(db, worker_id, now)
    if minutes_since_break is None or minutes_since_break >= 45:
        risk.reason_codes.append("NO_RECENT_RECORDED_BREAK")
        explanation["derived_features"]["minutes_since_recorded_break"] = minutes_since_break

    recs: list[Recommendation] = []
    for rec in recommendation_service.build_recommendations(
        worker_id=worker_id,
        org_id=org_id,
        assessment=assessment,
        risk=risk,
        minutes_since_break=minutes_since_break,
        is_simulated=is_simulated,
    ):
        db.add(rec)
        recs.append(rec)
    explanation["recommended_actions"] = [r.title for r in recs]

    alerts: list[Alert] = []
    if risk.risk_level in {RiskLevel.ELEVATED, RiskLevel.HIGH}:
        alerts.append(
            Alert(
                org_id=org_id,
                worker_id=worker_id,
                assessment_id=assessment.id,
                alert_type="workload_indicator",
                severity=AlertSeverity.HIGH if risk.risk_level == RiskLevel.HIGH else AlertSeverity.WARNING,
                status=AlertStatus.OPEN,
                title=f"Workload indicator: {worker.display_name}",
                message=(
                    f"Heuristic indicator is {risk.risk_level.value} "
                    f"(score {risk.risk_score:.0f}/100, not a calibrated probability). "
                    f"Reason codes: {', '.join(risk.reason_codes) or 'baseline'}."
                ),
                risk_score=risk.risk_score,
                reason_codes=list(risk.reason_codes),
                triggered_at=now,
                is_simulated=is_simulated,
            )
        )
    elif prediction.data_quality == DataQuality.MISSING:
        alerts.append(
            Alert(
                org_id=org_id,
                worker_id=worker_id,
                assessment_id=assessment.id,
                alert_type="sensor_data_quality",
                severity=AlertSeverity.INFO,
                status=AlertStatus.OPEN,
                title=f"Sensor data unavailable: {worker.display_name}",
                message="No confident assessment was produced because telemetry was missing or insufficient.",
                reason_codes=list(risk.reason_codes),
                triggered_at=now,
                is_simulated=is_simulated,
            )
        )
    for alert in alerts:
        db.add(alert)
    await db.flush()

    if publish:
        await manager.broadcast(
            EventEnvelope.build(
                "worker.activity.updated",
                {
                    "worker_id": str(worker_id),
                    "activity_class": prediction.activity_class,
                    "risk_level": risk.risk_level.value,
                    "risk_score": risk.risk_score,
                    "data_quality": prediction.data_quality.value,
                    "assessment_id": str(assessment.id),
                    "is_simulated": is_simulated,
                },
                org_id,
                source="simulator" if is_simulated else "device",
            ),
            org_id=org_id,
            worker_id=worker_id,
            required_permission="view:all_workers",
        )
        for alert in alerts:
            await manager.broadcast(
                EventEnvelope.build(
                    "alert.created",
                    {"alert_id": str(alert.id), "severity": alert.severity.value, "title": alert.title},
                    org_id,
                    source="simulator" if is_simulated else "device",
                ),
                org_id=org_id,
                required_permission="view:alerts",
            )

    return {
        "assessment_id": assessment.id,
        "worker_id": worker_id,
        "activity_class": prediction.activity_class,
        "confidence": prediction.confidence,
        "risk_score": risk.risk_score,
        "risk_level": risk.risk_level.value,
        "reason_codes": risk.reason_codes,
        "data_quality": prediction.data_quality.value,
        "model_version": assessment.model_version,
        "recommendations": [str(r.id) for r in recs],
        "alerts": [str(a.id) for a in alerts],
        "is_simulated": is_simulated,
    }


async def ingest_batch(
    db: AsyncSession,
    org_id: uuid.UUID,
    readings: list[SensorReadingCreate],
    *,
    is_simulated: bool = False,
    run_inference: bool = True,
    interval_seconds: float = 1.0,
    publish: bool = True,
) -> dict[str, Any]:
    """Persist a batch and run the real processing pipeline per affected worker."""
    created, worker_ids = await _persist_readings(db, readings, org_id, is_simulated)
    outcomes: list[dict[str, Any]] = []
    if run_inference:
        for worker_id in sorted(worker_ids, key=str):
            result = await process_window(
                db,
                org_id,
                worker_id,
                is_simulated=is_simulated,
                session_id=next((r.session_id for r in readings if r.worker_id == worker_id), None),
                interval_seconds=interval_seconds,
                publish=publish,
            )
            if result:
                outcomes.append(result)
    return {
        "accepted": len(created),
        "duplicates_skipped": len(readings) - len(created),
        "workers_processed": len(outcomes),
        "outcomes": outcomes,
    }
