"""Alembic environment of the Lab database (async, URL from LAB_DATABASE_URL)."""

import asyncio
import os

from alembic import context
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

import app.lab.artifacts.models  # noqa: F401  # registers the tables on the metadata
import app.lab.evaluation.results.models  # noqa: F401
import app.lab.quantization.calibration.models  # noqa: F401
import app.lab.quantization.layers.models  # noqa: F401
import app.lab.quantization.models  # noqa: F401
import app.lab.training.models  # noqa: F401
from app.db.lab import LabBase

target_metadata = LabBase.metadata


def _run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    engine = create_async_engine(os.environ["LAB_DATABASE_URL"])
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(
        url=os.environ["LAB_DATABASE_URL"], target_metadata=target_metadata
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(_run_online())
