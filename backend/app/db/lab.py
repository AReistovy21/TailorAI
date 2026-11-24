"""Engine and session factory of the Lab database (decision D1)."""

from flask import current_app
from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool


class LabBase(DeclarativeBase):
    """Declarative base of every Lab model."""

    metadata = MetaData(
        naming_convention={
            "ix": "%(table_name)s_%(column_0_name)s_idx",
            "uq": "%(table_name)s_%(column_0_name)s_unique",
            "ck": "%(table_name)s_%(constraint_name)s_check",
            "fk": "%(table_name)s_%(column_0_name)s_fkey",
            "pk": "%(table_name)s_pkey",
        }
    )


def build_lab_sessionmaker(url: str) -> async_sessionmaker[AsyncSession]:
    """Session factory for the Lab database (NullPool: see build_core_sessionmaker)."""
    engine = create_async_engine(
        url, poolclass=NullPool, connect_args={"server_settings": {"timezone": "UTC"}}
    )
    return async_sessionmaker(engine, expire_on_commit=False)


def get_lab_session() -> AsyncSession:
    """A new Lab session for the current request; use it with `async with`."""
    maker: async_sessionmaker[AsyncSession] = current_app.extensions["lab_sessionmaker"]
    return maker()
