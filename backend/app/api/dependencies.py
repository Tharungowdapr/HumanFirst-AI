"""Shared FastAPI dependencies: auth, tenancy, pagination and rate limiting."""
from __future__ import annotations

import time
import uuid
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Query, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import Permission, Role, has_permission
from app.core.security import verify_token
from app.db.session import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Validate the bearer token and return the active user."""
    if not token:
        raise UnauthorizedError("Authentication required", code="not_authenticated")
    try:
        payload = verify_token(token, expected_type="access")
        user_id = uuid.UUID(str(payload["sub"]))
    except (ValueError, KeyError) as exc:
        raise UnauthorizedError("Invalid or expired credentials", code="invalid_token") from exc

    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Account is inactive", code="inactive_user")
    return user


async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user


def require_role(*roles: Role) -> Callable[..., Any]:
    allowed = frozenset(roles)

    async def _checker(user: User = Depends(get_current_user)) -> User:
        if Role(user.role.value if hasattr(user.role, "value") else user.role) not in allowed:
            raise ForbiddenError("Your role cannot perform this action", code="role_denied")
        return user

    return _checker


def require_permission(permission: Permission) -> Callable[..., Any]:
    async def _checker(user: User = Depends(get_current_user)) -> User:
        role = Role(user.role.value if hasattr(user.role, "value") else user.role)
        if not has_permission(role, permission):
            raise ForbiddenError(f"Permission denied: {permission.value}", code="permission_denied")
        return user

    return _checker


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination_params(
    page: int = Query(1, ge=1, le=10000),
    page_size: int = Query(20, ge=1, le=200),
) -> Pagination:
    return Pagination(page=page, page_size=page_size)


class LoginRateLimiter:
    """Small in-process rate limiter for local/Single-instance deployments."""

    def __init__(self, limit: int, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        hits = self._hits[key]
        while hits and hits[0] < now - self.window:
            hits.popleft()
        if len(hits) >= self.limit:
            from app.core.exceptions import RateLimitError

            raise RateLimitError("Too many login attempts. Try again shortly.")
        hits.append(now)

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)


_settings = get_settings()
login_limiter = LoginRateLimiter(_settings.RATE_LIMIT_LOGIN, _settings.RATE_LIMIT_WINDOW_SECONDS)


async def client_ip(request: Request) -> str:
    """Return the direct peer address; never trust X-Forwarded-For by default."""
    return request.client.host if request.client else "unknown"
