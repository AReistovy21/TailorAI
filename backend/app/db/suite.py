"""Engine and session factory of the Suite database."""

from datetime import datetime

from flask import current_app
from sqlalchemy import Column, DateTime, MetaData, func
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.pool import NullPool


class SuiteBase(DeclarativeBase):
    """Declarative base of every Suite model."""

    metadata = MetaData(
        naming_convention={
            "ix": "%(table_name)s_%(column_0_name)s_idx",
            "uq": "%(table_name)s_%(column_0_name)s_unique",
            "fk": "%(table_name)s_%(column_0_name)s_fkey",
            "pk": "%(table_name)s_pkey",
        }
    )


class Timestamps:
    """created_at / updated_at columns, timezone-aware UTC."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


def timestamp_columns() -> tuple[Column[datetime], Column[datetime]]:
    """created_at / updated_at for plain association tables."""
    return (
        Column(
            "created_at",
            DateTime(timezone=True),
            server_default=func.now(),
            nullable=False,
        ),
        Column(
            "updated_at",
            DateTime(timezone=True),
            server_default=func.now(),
            nullable=False,
        ),
    )


def build_suite_sessionmaker(url: str) -> async_sessionmaker[AsyncSession]:
    """Session factory for the Suite database."""
    # shortcut: NullPool because Flask runs each async view in its own event loop
    # and asyncpg connections cannot cross loops; move to a pooled ASGI setup
    # if connection setup cost starts to matter.
    engine = create_async_engine(
        url, poolclass=NullPool, connect_args={"server_settings": {"timezone": "UTC"}}
    )
    return async_sessionmaker(engine, expire_on_commit=False)


def get_suite_session() -> AsyncSession:
    """A new Suite session for the current request; use it with `async with`."""
    maker: async_sessionmaker[AsyncSession] = current_app.extensions[
        "suite_sessionmaker"
    ]
    return maker()
