"""Alembic environment of the Suite database (async, URL from SUITE_DATABASE_URL)."""

import asyncio
import os

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

import app.suite.jobs.models
import app.suite.roles.models
import app.suite.users.models  # noqa: F401  # registers the tables on the metadata
from app.db.suite import SuiteBase

target_metadata = SuiteBase.metadata


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    engine = create_async_engine(os.environ["SUITE_DATABASE_URL"])
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=os.environ["SUITE_DATABASE_URL"], target_metadata=target_metadata
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_run_online())
