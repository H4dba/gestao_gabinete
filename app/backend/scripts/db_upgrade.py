"""Run alembic migrations before the app starts.

Handles the three states a database can be in:

1. Empty            -> `alembic upgrade head` creates everything.
2. Created by the old `Base.metadata.create_all` startup path (no
   `alembic_version` table, but `agents` already exists) -> stamp
   `0001_baseline` first, then upgrade, so the baseline is not replayed
   over an existing schema.
3. Already versioned -> plain `alembic upgrade head`.

Invoked by the Docker entrypoint and by _smoke.py.
"""

import asyncio
import logging
import os
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

BACKEND_DIR = Path(__file__).resolve().parent.parent
BASELINE_REVISION = "0001_baseline"

logger = logging.getLogger(__name__)


def _async_url(raw: str) -> str:
    """Normalize to the async driver the app already depends on."""
    url = make_url(raw)
    driver = url.drivername or ""
    if "+" in driver:
        return raw
    if driver in ("postgresql", "postgres"):
        return url.set(drivername="postgresql+asyncpg").render_as_string(hide_password=False)
    if driver == "sqlite":
        return url.set(drivername="sqlite+aiosqlite").render_as_string(hide_password=False)
    return raw


def _alembic_config() -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return cfg


async def _existing_tables(database_url: str) -> set:
    engine = create_async_engine(_async_url(database_url))
    try:
        async with engine.connect() as conn:
            return set(await conn.run_sync(lambda c: inspect(c).get_table_names()))
    finally:
        await engine.dispose()


def run_migrations() -> None:
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is required to run migrations")

    cfg = _alembic_config()
    tables = asyncio.run(_existing_tables(database_url))

    if "alembic_version" not in tables and "agents" in tables:
        logger.info(
            "Database predates alembic (created by create_all); stamping %s before upgrading",
            BASELINE_REVISION,
        )
        command.stamp(cfg, BASELINE_REVISION)

    logger.info("Running alembic upgrade head")
    command.upgrade(cfg, "head")
    logger.info("Migrations up to date")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s [db_upgrade] %(message)s")
    sys.path.insert(0, str(BACKEND_DIR))
    run_migrations()
