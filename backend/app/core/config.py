"""Application configuration using Pydantic Settings."""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from pydantic import AnyUrl, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "HumanFirst AI"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Database
    # SQLite is the zero-setup local default. Docker Compose overrides this with PostgreSQL.
    DATABASE_URL: str = "sqlite+aiosqlite:///./data/humanfirst.db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # Auth / Security
    AUTH_SECRET_KEY: str = "CHANGE_ME_IN_PRODUCTION_USE_LONG_RANDOM_STRING"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    CORS_ORIGINS: str | list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # AI Model
    MODEL_PATH: str = "../ml/artifacts/activity_model.joblib"
    MODEL_VERSION: str = "pamap2-rf-v1.0.0"

    # Demo bootstrap: create the demo organisation/users if the database is empty.
    SEED_DEMO_ON_STARTUP: bool = True
    SENSOR_BATCH_MAX: int = 500
    WS_MAX_QUEUE: int = 100
    RATE_LIMIT_LOGIN: int = 10

    # Simulation bounds
    SIMULATION_ENABLED: bool = True
    SIMULATION_MAX_WORKERS: int = Field(default=100, ge=1, le=500)
    SIMULATION_MAX_DEPT: int = Field(default=10, ge=1, le=20)
    SIMULATION_MAX_SPEED: float = Field(default=10.0, ge=0.1, le=50.0)
    SIMULATION_MIN_SPEED: float = Field(default=0.1, ge=0.01, le=1.0)
    SIMULATION_MAX_MISSING_RATE: float = Field(default=0.5, ge=0.0, le=1.0)
    SIMULATION_MAX_NOISE: float = Field(default=1.0, ge=0.0, le=1.0)

    # Prometheus
    METRICS_ENABLED: bool = True

    # Rate limiting
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: Any) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return v.replace("postgres://", "postgresql+psycopg://", 1)
            if v.startswith("postgresql://"):
                return v.replace("postgresql://", "postgresql+psycopg://", 1)
        return str(v)

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        allowed = {"development", "staging", "production", "test"}
        if v not in allowed:
            raise ValueError(f"ENVIRONMENT must be one of {allowed}")
        return v

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def is_development(self) -> bool:
        return self.ENVIRONMENT == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


# Convenience alias
settings = get_settings()
