#!/usr/bin/env python3
"""Idempotently create the local schema and demo accounts.

Run from the repository root:

    python scripts/seed_demo_data.py

The same seeding logic runs automatically on backend startup when
``SEED_DEMO_ON_STARTUP=true``. This script is useful when you want to reset or
verify the demo database without starting the API server.
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"

# Settings and the default SQLite URL are relative to backend/, so switch there
# before importing application modules.
os.chdir(BACKEND_DIR)
sys.path.insert(0, str(BACKEND_DIR))

from app.bootstrap import DEMO_ACCOUNTS, init_database, seed_demo_data  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.session import dispose_engine, get_session_factory  # noqa: E402


async def main() -> None:
    cfg = get_settings()
    await init_database()
    factory = get_session_factory()
    async with factory() as db:
        created = await seed_demo_data(db)
    await dispose_engine()

    print(f"Database: {cfg.DATABASE_URL}")
    print("Demo accounts (all are fictional @humanfirst.example.com identities):")
    for email, password, _full_name, role in DEMO_ACCOUNTS:
        marker = "created" if email in created else "already present"
        print(f"  {role.value:<12} {email:<38} {password:<22} [{marker}]")
    print("No real worker records or wearable data are created by this script.")


if __name__ == "__main__":
    asyncio.run(main())
