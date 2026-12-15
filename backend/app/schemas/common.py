"""Common Pydantic v2 schemas shared across endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Query parameters for paginated list endpoints."""

    page: int = Field(default=1, ge=1, description="1-based page number")
    page_size: int = Field(default=20, ge=1, le=200, description="Items per page")

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper."""

    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
    total_pages: int = Field(ge=0)


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    error: str
    detail: str | None = None
    code: str | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class HealthResponse(BaseModel):
    """Service health and readiness check response."""

    status: str = "ok"
    app_name: str = "HumanFirst AI"
    version: str = "0.1.0"
    environment: str = "development"
    database: str = "unknown"
    redis: str = "unknown"
    model_loaded: bool = False
    model_version: str = "unknown"

    model_config = ConfigDict(protected_namespaces=())
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WebSocketEvent(BaseModel):
    """Real-time WebSocket event envelope."""

    model_config = ConfigDict(from_attributes=True)

    event_type: str
    channel: str = "default"
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
