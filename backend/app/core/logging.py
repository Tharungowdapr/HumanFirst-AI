"""Structured logging configuration using structlog."""
from __future__ import annotations

import logging
import sys
import uuid
from typing import Any

import structlog
from structlog.types import EventDict, WrappedLogger

from app.core.config import get_settings

_REDACTED = "***REDACTED***"
_SENSITIVE_KEYS = frozenset({
    "password", "token", "api_key", "authorization", "secret",
    "access_token", "refresh_token", "jwt", "credential",
})


class RedactionProcessor:
    """Remove sensitive fields from log records."""

    def __call__(self, logger: WrappedLogger, method: str, event_dict: EventDict) -> EventDict:
        for key in list(event_dict.keys()):
            if key.lower() in _SENSITIVE_KEYS:
                event_dict[key] = _REDACTED
        return event_dict


class ServiceNameProcessor:
    """Add service name to every log record."""

    def __call__(self, logger: WrappedLogger, method: str, event_dict: EventDict) -> EventDict:
        event_dict["service"] = "humanfirst-ai"
        return event_dict


class EnvironmentProcessor:
    """Add environment to every log record."""

    def __call__(self, logger: WrappedLogger, method: str, event_dict: EventDict) -> EventDict:
        try:
            event_dict["env"] = get_settings().ENVIRONMENT
        except Exception:
            event_dict["env"] = "unknown"
        return event_dict


def _configure_structlog() -> None:
    cfg = get_settings()

    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        ServiceNameProcessor(),
        EnvironmentProcessor(),
        RedactionProcessor(),
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.StackInfoRenderer(),
    ]

    if cfg.ENVIRONMENT == "production":
        renderer: Any = structlog.processors.JSONRenderer()
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=True)

    structlog.configure(
        processors=shared_processors + [
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    formatter = structlog.stdlib.ProcessorFormatter(
        processors=[
            structlog.stdlib.ProcessorFormatter.remove_processors_meta,
            renderer,
        ],
        foreign_pre_chain=shared_processors,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(getattr(logging, cfg.LOG_LEVEL.upper(), logging.INFO))

    # Silence noisy libraries
    for noisy in ("uvicorn.access", "sqlalchemy.engine"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


_configured = False


def _ensure_configured() -> None:
    global _configured
    if not _configured:
        _configure_structlog()
        _configured = True


def get_logger(name: str = __name__) -> structlog.stdlib.BoundLogger:
    _ensure_configured()
    return structlog.get_logger(name)


def configure_logging() -> None:
    """Public entry point used by the application lifespan."""
    _ensure_configured()
