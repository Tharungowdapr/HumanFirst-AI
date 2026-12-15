"""Database bootstrap and demo seeding. No real worker data is ever created."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_engine_from_config

from app import models  # noqa: F401 - registers ORM metadata
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_engine, get_session_factory
from app.models.organization import Department, Organization
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

DEMO_ORG_SLUG = "humanfirst-demo"
DEMO_ACCOUNTS = [
    ("admin@humanfirst.example.com", "DemoAdmin!2026", "Demo Administrator", UserRole.ADMIN),
    ("supervisor@humanfirst.example.com", "DemoSupervisor!2026", "Demo Supervisor", UserRole.SUPERVISOR),
    ("operator@humanfirst.example.com", "DemoOperator!2026", "Demo Operator", UserRole.OPERATOR),
]


async def init_database() -> None:
    """Create tables for local development (Alembic is used for managed deployments)."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def seed_demo_data(db: AsyncSession) -> dict[str, str]:
    """Create the demo organization, roles and two clearly fictional workers."""
    org = (
        await db.execute(select(Organization).where(Organization.slug == DEMO_ORG_SLUG))
    ).scalar_one_or_none()
    if org is None:
        org = Organization(
            id=uuid.uuid5(uuid.NAMESPACE_URL, "humanfirst-demo-org"),
            name="HumanFirst Demo Factory",
            slug=DEMO_ORG_SLUG,
            settings_json={"timezone": "Asia/Kolkata", "demo": True},
        )
        db.add(org)
        await db.flush()

    dept_names = ["Assembly", "Packaging", "Quality"]
    depts = list(
        (
            await db.execute(select(Department).where(Department.org_id == org.id))
        ).scalars()
    )
    existing_names = {d.name for d in depts}
    for name in dept_names:
        if name not in existing_names:
            db.add(Department(org_id=org.id, name=name, description="Demo department"))
    await db.flush()

    credentials: dict[str, str] = {}
    for email, password, full_name, role in DEMO_ACCOUNTS:
        existing = (
            await db.execute(select(User).where(User.email == email))
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                User(
                    org_id=org.id,
                    email=email,
                    password_hash=hash_password(password),
                    full_name=full_name,
                    role=role,
                    is_active=True,
                )
            )
            credentials[email] = password
    await db.commit()
    return credentials


async def ensure_bootstrap() -> None:
    """Used at startup: create schema and demo accounts when configured."""
    cfg = get_settings()
    await init_database()
    if cfg.SEED_DEMO_ON_STARTUP:
        factory = get_session_factory()
        async with factory() as db:
            await seed_demo_data(db)
