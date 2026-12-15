"""Role-based access control for HumanFirst AI."""
from __future__ import annotations

import enum
from collections.abc import Callable
from typing import Any

from fastapi import Depends

from app.core.exceptions import ForbiddenError


class Role(str, enum.Enum):
    WORKER = "worker"
    SUPERVISOR = "supervisor"
    ADMIN = "admin"
    OPERATOR = "operator"


class Permission(str, enum.Enum):
    # Worker permissions
    VIEW_OWN_DATA = "view:own_data"
    VIEW_ALL_WORKERS = "view:all_workers"
    MANAGE_WORKERS = "manage:workers"

    # Sensor data
    INGEST_SENSOR_DATA = "ingest:sensor_data"
    VIEW_SENSOR_DATA = "view:sensor_data"

    # Analytics
    VIEW_ANALYTICS = "view:analytics"
    VIEW_DEPT_ANALYTICS = "view:dept_analytics"

    # Alerts
    VIEW_ALERTS = "view:alerts"
    ACKNOWLEDGE_ALERTS = "acknowledge:alerts"
    RESOLVE_ALERTS = "resolve:alerts"

    # Recommendations / Scheduling
    VIEW_RECOMMENDATIONS = "view:recommendations"
    APPROVE_RECOMMENDATIONS = "approve:recommendations"

    # Simulation
    RUN_SIMULATION = "run:simulation"
    MANAGE_SIMULATION = "manage:simulation"

    # Settings
    VIEW_SETTINGS = "view:settings"
    MANAGE_SETTINGS = "manage:settings"

    # Devices / Integrations
    MANAGE_DEVICES = "manage:devices"
    MANAGE_INTEGRATIONS = "manage:integrations"

    # Admin
    VIEW_AUDIT_LOG = "view:audit_log"
    VIEW_SYSTEM_HEALTH = "view:system_health"
    MANAGE_USERS = "manage:users"
    MANAGE_MODEL = "manage:model"


ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.WORKER: frozenset({
        Permission.VIEW_OWN_DATA,
        Permission.INGEST_SENSOR_DATA,
    }),
    Role.SUPERVISOR: frozenset({
        Permission.VIEW_OWN_DATA,
        Permission.VIEW_ALL_WORKERS,
        Permission.VIEW_SENSOR_DATA,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_DEPT_ANALYTICS,
        Permission.VIEW_ALERTS,
        Permission.ACKNOWLEDGE_ALERTS,
        Permission.RESOLVE_ALERTS,
        Permission.VIEW_RECOMMENDATIONS,
        Permission.APPROVE_RECOMMENDATIONS,
        Permission.RUN_SIMULATION,
        Permission.MANAGE_SIMULATION,
        Permission.VIEW_SETTINGS,
    }),
    Role.ADMIN: frozenset({
        Permission.VIEW_OWN_DATA,
        Permission.VIEW_ALL_WORKERS,
        Permission.MANAGE_WORKERS,
        Permission.INGEST_SENSOR_DATA,
        Permission.VIEW_SENSOR_DATA,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_DEPT_ANALYTICS,
        Permission.VIEW_ALERTS,
        Permission.ACKNOWLEDGE_ALERTS,
        Permission.RESOLVE_ALERTS,
        Permission.VIEW_RECOMMENDATIONS,
        Permission.APPROVE_RECOMMENDATIONS,
        Permission.RUN_SIMULATION,
        Permission.MANAGE_SIMULATION,
        Permission.VIEW_SETTINGS,
        Permission.MANAGE_SETTINGS,
        Permission.MANAGE_DEVICES,
        Permission.MANAGE_INTEGRATIONS,
        Permission.VIEW_AUDIT_LOG,
        Permission.VIEW_SYSTEM_HEALTH,
        Permission.MANAGE_USERS,
        Permission.MANAGE_MODEL,
    }),
    Role.OPERATOR: frozenset({
        Permission.VIEW_ALL_WORKERS,
        Permission.VIEW_SENSOR_DATA,
        Permission.VIEW_ANALYTICS,
        Permission.VIEW_DEPT_ANALYTICS,
        Permission.VIEW_ALERTS,
        Permission.ACKNOWLEDGE_ALERTS,
        Permission.RUN_SIMULATION,
        Permission.MANAGE_SIMULATION,
        Permission.VIEW_SETTINGS,
        Permission.MANAGE_DEVICES,
        Permission.MANAGE_INTEGRATIONS,
    }),
}


def has_permission(role: Role, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def require_permission(permission: Permission) -> Callable[..., Any]:
    """
    FastAPI dependency factory that checks the current user has a permission.
    Import get_current_active_user lazily to avoid circular imports.
    """
    async def _check(current_user: Any = Depends(_lazy_get_current_user())) -> Any:
        role = Role(current_user.role)
        if not has_permission(role, permission):
            raise ForbiddenError(
                f"Permission denied: {permission.value}",
                code="permission_denied",
            )
        return current_user

    return _check


def _lazy_get_current_user():
    from app.api.dependencies import get_current_active_user
    return get_current_active_user


def can_access_worker(requesting_user: Any, target_worker_id: str) -> bool:
    """
    Check whether a user may access a specific worker'"'"'s data.
    Workers can only see their own data; supervisors/admins can see all.
    """
    role = Role(requesting_user.role)
    if role in {Role.SUPERVISOR, Role.ADMIN, Role.OPERATOR}:
        return True
    # Worker can only access their own linked worker profile
    return str(getattr(requesting_user, "worker_id", None)) == str(target_worker_id)
