"""Async SQLAlchemy engine and session factory."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from sqlalchemy import event

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def _get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        cfg = get_settings()
        if cfg.DATABASE_URL.startswith("sqlite"):
            from pathlib import Path

            db_path = cfg.DATABASE_URL.split("///", 1)[-1]
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        engine_kwargs: dict[str, object] = {
            "echo": cfg.DEBUG,
            "pool_pre_ping": True,
        }
        is_sqlite = cfg.DATABASE_URL.startswith("sqlite")
        if is_sqlite:
            # Local demos run one background simulation writer alongside API
            # readers. WAL + busy_timeout prevents transient lock failures.
            engine_kwargs["connect_args"] = {"timeout": 30, "check_same_thread": False}
        else:
            engine_kwargs["pool_size"] = 10
            engine_kwargs["max_overflow"] = 20
        _engine = create_async_engine(cfg.DATABASE_URL, **engine_kwargs)
        if is_sqlite:
            @event.listens_for(_engine.sync_engine, "connect")
            def _configure_sqlite(dbapi_connection, _connection_record) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA busy_timeout=30000")
                cursor.execute("PRAGMA synchronous=NORMAL")
                cursor.close()
    return _engine


def _get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=_get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


def get_engine() -> AsyncEngine:
    """Return the shared async engine (used by bootstrap and migrations)."""
    return _get_engine()


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return the shared session factory (used by background tasks)."""
    return _get_session_factory()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yields an async database session."""
    factory = _get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def check_db_health() -> dict[str, str]:
    """Check database connectivity. Returns status dict."""
    try:
        engine = _get_engine()
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        return {"status": "healthy"}
    except Exception as exc:
        logger.error("Database health check failed", error=str(exc))
        return {"status": "unhealthy", "error": str(exc)}


async def dispose_engine() -> None:
    """Dispose the engine (called on shutdown)."""
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None
