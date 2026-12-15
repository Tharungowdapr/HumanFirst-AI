"""Audit trail helpers. Audit events are append-only and never contain secrets."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditEvent
from app.models.user import User


async def record_audit(
    db: AsyncSession,
    *,
    org_id: uuid.UUID | str,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    summary: str | None = None,
    actor: User | None = None,
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditEvent:
    """Persist a security-relevant state change. Caller owns the transaction."""
    event = AuditEvent(
        org_id=uuid.UUID(str(org_id)) if not isinstance(org_id, uuid.UUID) else org_id,
        actor_id=actor.id if actor else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        summary=summary,
        metadata_json=_safe_metadata(metadata),
        ip_address=ip_address,
        occurred_at=datetime.now(timezone.utc),
    )
    db.add(event)
    return event


_SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "api_key", "secret", "authorization"}


def _safe_metadata(data: dict[str, Any] | None) -> dict[str, Any] | None:
    """Redact sensitive keys before an audit event is written."""
    if not data:
        return None
    cleaned: dict[str, Any] = {}
    for key, value in data.items():
        if key.lower() in _SENSITIVE_KEYS or "secret" in key.lower():
            cleaned[key] = "[REDACTED]"
        else:
            cleaned[key] = value if isinstance(value, (str, int, float, bool, type(None))) else str(value)
    return cleaned
