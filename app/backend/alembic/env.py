#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Alembic environment.

The database URL comes from the DATABASE_URL environment variable (the same one
the app uses) — alembic.ini deliberately leaves sqlalchemy.url empty so the
connection string never lives in the repo.
"""

import asyncio
import importlib
import os
import pkgutil
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine


def clear_backend_import_cache():
    roots = ("core.database", "models")
    prefixes = tuple(f"{root}." for root in roots)
    for module_name in list(sys.modules):
        if module_name in roots or module_name.startswith(prefixes):
            sys.modules.pop(module_name, None)
    importlib.invalidate_caches()


clear_backend_import_cache()
from core.database import Base
import models

# Automatically import all ORM models under models/ so Base.metadata is complete
for _, module_name, _ in pkgutil.iter_modules(models.__path__):
    importlib.import_module(f"{models.__name__}.{module_name}")

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _async_database_url() -> str:
    """DATABASE_URL, normalized to an async driver that SQLAlchemy asyncio accepts."""
    raw = os.environ.get("DATABASE_URL") or config.get_main_option("sqlalchemy.url") or ""
    if not raw:
        raise RuntimeError("DATABASE_URL is required to run migrations")

    url = make_url(raw)
    driver = url.drivername or ""
    if "+" not in driver:
        if driver == "sqlite":
            url = url.set(drivername="sqlite+aiosqlite")
        elif driver in ("postgresql", "postgres"):
            url = url.set(drivername="postgresql+asyncpg")
    return url.render_as_string(hide_password=False)


DATABASE_URL = _async_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")


def _configure(sync_connection):
    context.configure(
        connection=sync_connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        # SQLite cannot ALTER columns in place; batch mode rebuilds the table.
        render_as_batch=IS_SQLITE,
    )


def run_migrations_offline():
    context.configure(
        url=DATABASE_URL,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=IS_SQLITE,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online():
    connectable = create_async_engine(DATABASE_URL, poolclass=pool.NullPool)
    async with connectable.connect() as connection:
        await connection.run_sync(_configure)
        async with connection.begin():
            await connection.run_sync(lambda _: context.run_migrations())
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
