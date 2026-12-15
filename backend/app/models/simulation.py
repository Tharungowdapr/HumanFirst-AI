"""Simulation session and scenario ORM models."""
from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy import JSON, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin


class SimulationStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
    COMPLETED = "completed"
    FAILED = "failed"


class SimulationScenario(UUIDMixin, TimestampMixin, Base):
    """Reusable simulation scenario template."""

    __tablename__ = "simulation_scenarios"

    org_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    worker_count: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    speed_multiplier: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    missing_data_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    noise_level: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)
    config_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    sessions: Mapped[list["SimulationSession"]] = relationship(back_populates="scenario")


class SimulationSession(UUIDMixin, TimestampMixin, Base):
    """Active or historical synthetic workforce simulation session."""

    __tablename__ = "simulation_sessions"

    org_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("simulation_scenarios.id", ondelete="SET NULL"), nullable=True
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[SimulationStatus] = mapped_column(
        Enum(SimulationStatus), nullable=False, default=SimulationStatus.PENDING, index=True
    )
    worker_count: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    speed_multiplier: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    missing_data_rate: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    noise_level: Mapped[float] = mapped_column(Float, default=0.05, nullable=False)
    events_generated: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    config_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    scenario: Mapped["SimulationScenario | None"] = relationship(back_populates="sessions")
