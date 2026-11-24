"""Alembic environment of the Core database (async, URL from CORE_DATABASE_URL)."""

import asyncio
import os

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

import app.core.auth.models
import app.core.hf_token.models  # noqa: F401
import app.core.jobs.models  # noqa: F401  # registers the tables on the metadata
import app.core.provider_credentials.models  # noqa: F401
from app.db.core import CoreBase

target_metadata = CoreBase.metadata


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    engine = create_async_engine(os.environ["CORE_DATABASE_URL"])
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=os.environ["CORE_DATABASE_URL"], target_metadata=target_metadata
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_run_online())
