"""Analytics derived exclusively from persisted records."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert, AlertStatus
from app.models.assessment import AIAssessment, Recommendation, RecommendationStatus, RiskLevel
from app.models.sensor import ActivitySegment, SensorReading
from app.models.worker import WorkerProfile


def _window(hours: int | None) -> datetime | None:
    return datetime.now(timezone.utc) - timedelta(hours=hours) if hours else None


async def overview(db: AsyncSession, org_id: uuid.UUID, hours: int | None = None) -> dict[str, Any]:
    since = _window(hours)
    workers_q = select(WorkerProfile).where(WorkerProfile.org_id == org_id)
    workers = list((await db.execute(workers_q)).scalars())
    alerts_q = select(Alert).where(Alert.org_id == org_id, Alert.status == AlertStatus.OPEN)
    if since:
        alerts_q = alerts_q.where(Alert.triggered_at >= since)
    open_alerts = len((await db.execute(alerts_q)).all())
    recs_q = select(func.count()).select_from(Recommendation).where(
        Recommendation.org_id == org_id, Recommendation.status == RecommendationStatus.PENDING
    )
    pending = (await db.execute(recs_q)).scalar_one()
    assess_q = select(AIAssessment).where(AIAssessment.org_id == org_id)
    if since:
        assess_q = assess_q.where(AIAssessment.assessed_at >= since)
    assessments = list((await db.execute(assess_q.order_by(AIAssessment.assessed_at.desc()).limit(5000))).scalars())
    avg_risk = sum(a.risk_score for a in assessments) / len(assessments) if assessments else 0.0
    high = len({a.worker_id for a in assessments if a.risk_level in (RiskLevel.HIGH, RiskLevel.ELEVATED)})
    dq_scores = {"good": 1.0, "degraded": 0.6, "missing": 0.0}
    quality = (
        sum(dq_scores.get(a.data_quality, 0.0) for a in assessments) / len(assessments)
        if assessments
        else 0.0
    )
    last_seen = (
        await db.execute(
            select(func.max(SensorReading.timestamp)).where(
                SensorReading.worker_id.in_([w.id for w in workers]) if workers else False
            )
        )
    ).scalar()
    return {
        "total_workers": len(workers),
        "active_workers": len([w for w in workers if w.is_simulated or last_seen is not None]),
        "simulated_workers": len([w for w in workers if w.is_simulated]),
        "open_alerts": open_alerts,
        "pending_recommendations": int(pending),
        "average_risk_score": round(float(avg_risk), 2),
        "high_risk_workers": high,
        "data_quality_score": round(float(quality), 3),
        "last_sensor_at": last_seen,
        "assessment_count": len(assessments),
    }


async def activity_distribution(
    db: AsyncSession, org_id: uuid.UUID, hours: int | None = None
) -> dict[str, Any]:
    since = _window(hours)
    q = (
        select(ActivitySegment.activity_class, func.count())
        .join(WorkerProfile, WorkerProfile.id == ActivitySegment.worker_id)
        .where(WorkerProfile.org_id == org_id)
        .group_by(ActivitySegment.activity_class)
    )
    if since:
        q = q.where(ActivitySegment.start_time >= since)
    rows = (await db.execute(q)).all()
    dist = {str(name): int(count) for name, count in rows}
    total = sum(dist.values())
    return {
        "total_segments": total,
        "distribution": dist,
        "percentages": {k: round(100.0 * v / total, 1) for k, v in dist.items()} if total else {},
        "window_start": since,
        "window_end": datetime.now(timezone.utc),
    }


async def data_quality(db: AsyncSession, org_id: uuid.UUID, hours: int | None = None) -> dict[str, Any]:
    since = _window(hours)
    q = select(AIAssessment).join(
        WorkerProfile, WorkerProfile.id == AIAssessment.worker_id
    ).where(WorkerProfile.org_id == org_id)
    if since:
        q = q.where(AIAssessment.assessed_at >= since)
    assessments = list((await db.execute(q.limit(5000))).scalars())
    counts = {"good": 0, "degraded": 0, "missing": 0}
    for a in assessments:
        if a.data_quality in counts:
            counts[a.data_quality] += 1
    total = sum(counts.values())
    completeness = (counts["good"] + 0.6 * counts["degraded"]) / total if total else 0.0
    return {
        "overall_quality": "good" if completeness >= 0.8 else "degraded" if completeness >= 0.4 else "poor",
        "completeness_ratio": round(completeness, 3),
        "good_windows": counts["good"],
        "degraded_windows": counts["degraded"],
        "missing_windows": counts["missing"],
        "missing_channels": [],
    }


async def risk_counts(db: AsyncSession, org_id: uuid.UUID, hours: int | None = None) -> dict[str, int]:
    since = _window(hours)
    q = (
        select(AIAssessment.risk_level, func.count())
        .join(WorkerProfile, WorkerProfile.id == AIAssessment.worker_id)
        .where(WorkerProfile.org_id == org_id)
        .group_by(AIAssessment.risk_level)
    )
    if since:
        q = q.where(AIAssessment.assessed_at >= since)
    rows = (await db.execute(q)).all()
    return {str(r[0].value if hasattr(r[0], "value") else r[0]): int(r[1]) for r in rows}


async def department_workload(db: AsyncSession, org_id: uuid.UUID, hours: int | None = None) -> list[dict]:
    from app.models.organization import Department

    since = _window(hours)
    q = (
        select(Department.name, func.avg(AIAssessment.risk_score), func.count())
        .join(WorkerProfile, WorkerProfile.dept_id == Department.id)
        .join(AIAssessment, AIAssessment.worker_id == WorkerProfile.id)
        .where(Department.org_id == org_id)
        .group_by(Department.name)
    )
    if since:
        q = q.where(AIAssessment.assessed_at >= since)
    rows = (await db.execute(q)).all()
    return [
        {"department": name, "average_risk": round(float(avg), 2), "assessments": int(count)}
        for name, avg, count in rows
    ]


async def workload_trend(db: AsyncSession, org_id: uuid.UUID, hours: int | None = None) -> list[dict]:
    since = _window(hours or 4)
    rows = list(
        (
            await db.execute(
                select(AIAssessment)
                .join(WorkerProfile, WorkerProfile.id == AIAssessment.worker_id)
                .where(WorkerProfile.org_id == org_id, AIAssessment.assessed_at >= since)
                .order_by(AIAssessment.assessed_at)
                .limit(5000)
            )
        ).scalars()
    )
    buckets: dict[str, list[float]] = {}
    for a in rows:
        key = a.assessed_at.strftime("%Y-%m-%dT%H:%M:00Z")
        buckets.setdefault(key, []).append(a.risk_score)
    return [
        {"timestamp": k, "average_risk": round(sum(v) / len(v), 2), "samples": len(v)}
        for k, v in sorted(buckets.items())
    ]


async def alert_summary(db: AsyncSession, org_id: uuid.UUID, hours: int | None = None) -> dict[str, Any]:
    since = _window(hours)
    q = select(Alert).where(Alert.org_id == org_id)
    if since:
        q = q.where(Alert.triggered_at >= since)
    rows = list((await db.execute(q.limit(5000))).scalars())
    by_severity: dict[str, int] = {}
    for a in rows:
        sev = a.severity.value if hasattr(a.severity, "value") else str(a.severity)
        by_severity[sev] = by_severity.get(sev, 0) + 1
    return {
        "total": len(rows),
        "open": len([a for a in rows if a.status == AlertStatus.OPEN]),
        "acknowledged": len([a for a in rows if a.status == AlertStatus.ACKNOWLEDGED]),
        "resolved": len([a for a in rows if a.status == AlertStatus.RESOLVED]),
        "by_severity": by_severity,
    }


async def break_summary(db: AsyncSession, org_id: uuid.UUID, hours: int | None = None) -> dict[str, Any]:
    from app.models.worker import BreakRecord

    since = _window(hours)
    q = select(func.count()).select_from(BreakRecord).where(BreakRecord.org_id == org_id)
    if since:
        q = q.where(BreakRecord.started_at >= since)
    return {"recorded_breaks": int((await db.execute(q)).scalar_one())}


async def recent_events(db: AsyncSession, org_id: uuid.UUID, limit: int = 20) -> list[dict[str, Any]]:
    rows = list(
        (
            await db.execute(
                select(AIAssessment)
                .join(WorkerProfile, WorkerProfile.id == AIAssessment.worker_id)
                .where(WorkerProfile.org_id == org_id)
                .order_by(AIAssessment.assessed_at.desc())
                .limit(limit)
            )
        ).scalars()
    )
    return [
        {
            "assessment_id": str(a.id),
            "worker_id": str(a.worker_id),
            "timestamp": a.assessed_at,
            "activity": a.activity_class,
            "risk_level": a.risk_level.value if hasattr(a.risk_level, "value") else str(a.risk_level),
            "risk_score": a.risk_score,
            "is_simulated": a.is_simulated,
        }
        for a in rows
    ]
