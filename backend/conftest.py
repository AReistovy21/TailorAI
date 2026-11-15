"""Shared fixtures: a migrated Suite test database, a fake session store, logins."""

import asyncio
import os
import secrets
import uuid
from collections.abc import Callable, Coroutine, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import hash_password
from app.core.sessions import SESSION_COOKIE, SessionData, session_key
from app.core.settings import Settings
from app.db.suite import build_suite_sessionmaker
from app.main import create_app
from app.suite.roles.models import Permission, Role
from app.suite.users.models import Group, User

ALLOWED_ORIGIN = "http://localhost:5173"
BACKEND_DIR = Path(__file__).resolve().parent
TABLES = (
    "auth_logs, api_keys, invitations, fit_users, jobs, user_groups, groups, users, "
    "role_permissions, roles, permissions"
)


def run[T](coro: Coroutine[object, object, T]) -> T:
    """Run one coroutine to completion from a synchronous test."""
    return asyncio.run(coro)


def alembic_config() -> Config:
    """The Alembic config of the Suite database environment."""
    return Config(str(BACKEND_DIR / "alembic.ini"), ini_section="suite")


class FakeSessionStore:
    """In-memory stand-in for the Redis session store."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.sets: dict[str, set[str]] = {}
        self.ttls: dict[str, int] = {}

    def get(self, key: str) -> str | None:
        return self.values.get(key)

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self.values[key] = value

    def delete(self, *keys: str) -> None:
        for key in keys:
            self.values.pop(key, None)
            self.sets.pop(key, None)

    def add_member(self, key: str, member: str, ttl_seconds: int) -> None:
        self.sets.setdefault(key, set()).add(member)

    def members(self, key: str) -> frozenset[str]:
        return frozenset(self.sets.get(key, ()))

    def incr(self, key: str, ttl_seconds: int) -> int:
        self.ttls.setdefault(key, ttl_seconds)
        self.values[key] = str(int(self.values.get(key, "0")) + 1)
        return int(self.values[key])

    def ttl(self, key: str) -> int:
        return self.ttls.get(key, -2)

    def put(self, session_id: str, data: SessionData) -> None:
        self.values[session_key(session_id)] = data.model_dump_json(by_alias=True)


@pytest.fixture(scope="session")
def suite_database_url() -> str:
    url = os.environ.get("TEST_SUITE_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_SUITE_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["SUITE_DATABASE_URL"] = url
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("ALLOWED_ORIGIN", ALLOWED_ORIGIN)
    command.upgrade(alembic_config(), "head")
    return url


@pytest.fixture
def session_store() -> FakeSessionStore:
    return FakeSessionStore()


@pytest.fixture
def app(suite_database_url: str, session_store: FakeSessionStore) -> Iterator[Flask]:
    settings = Settings(
        suite_database_url=suite_database_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
    )
    run(_truncate(settings))
    yield create_app(settings, session_store=session_store)


async def _truncate(settings: Settings) -> None:
    async with build_suite_sessionmaker(settings.suite_database_url)() as session:
        await session.execute(text(f"TRUNCATE {TABLES} CASCADE"))
        await session.commit()


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


def sessionmaker_of(app: Flask) -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] = app.extensions["suite_sessionmaker"]
    return maker


@dataclass(frozen=True)
class Login:
    user_id: uuid.UUID
    role_id: uuid.UUID
    csrf: str

    @property
    def headers(self) -> dict[str, str]:
        return {"X-CSRF-Token": self.csrf}


LoginFactory = Callable[..., Login]


@pytest.fixture
def login(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> LoginFactory:
    """Log the client in as a new active user with the given role or permissions."""

    def _login(
        permissions: list[str] | None = None,
        *,
        role_name: str | None = None,
        groups: list[str] | None = None,
        is_active: bool = True,
    ) -> Login:
        user_id, role_id = run(
            _create_user(app, permissions or [], role_name, groups or [], is_active)
        )
        return sign_in(client, session_store, user_id, role_id)

    return _login


def sign_in(
    client: FlaskClient, store: FakeSessionStore, user_id: uuid.UUID, role_id: uuid.UUID
) -> Login:
    """Store a server-side session for the user and send its cookie."""
    session_id, csrf = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    store.put(session_id, SessionData(user_id=user_id, csrf_token=csrf))
    client.set_cookie(SESSION_COOKIE, session_id)
    return Login(user_id=user_id, role_id=role_id, csrf=csrf)


async def _get_or_create_groups(
    session: AsyncSession, names: list[str]
) -> list[Group]:
    if not names:
        return []
    existing = {
        g.name: g
        for g in await session.scalars(select(Group).where(Group.name.in_(names)))
    }
    return [existing.get(name) or Group(name=name) for name in names]


async def _create_user(
    app: Flask,
    permissions: list[str],
    role_name: str | None,
    groups: list[str],
    is_active: bool,
) -> tuple[uuid.UUID, uuid.UUID]:
    async with sessionmaker_of(app)() as session:
        if role_name is None:
            rows = await session.scalars(
                select(Permission).where(Permission.name.in_(permissions))
            )
            role = Role(name=f"r_{uuid.uuid4().hex[:12]}", permissions=list(rows))
            session.add(role)
        else:
            role = (
                await session.scalars(select(Role).where(Role.name == role_name))
            ).one()
        user = User(
            email=f"{uuid.uuid4().hex[:12]}@example.com",
            password_hash="not-a-real-hash",
            is_active=is_active,
            role=role,
            groups=await _get_or_create_groups(session, groups),
        )
        session.add(user)
        await session.commit()
        bloom = app.extensions.get("suite_email_bloom")
        if bloom is not None:
            bloom.add(user.email)
        return user.id, role.id


def assign_role(app: Flask, role_id: uuid.UUID) -> uuid.UUID:
    """Create an active user holding the role; return the user id."""

    async def _assign() -> uuid.UUID:
        async with sessionmaker_of(app)() as session:
            user = User(
                email=f"{uuid.uuid4().hex[:12]}@example.com",
                password_hash="not-a-real-hash",
                role_id=role_id,
            )
            session.add(user)
            await session.commit()
            bloom = app.extensions.get("suite_email_bloom")
            if bloom is not None:
                bloom.add(user.email)
            return user.id

    return run(_assign())


def create_user(
    app: Flask,
    email: str,
    password: str,
    *,
    role_name: str = "admin",
    groups: list[str] | None = None,
    is_active: bool = True,
) -> uuid.UUID:
    """Create a user with a real password hash; return the user id."""

    async def _create() -> uuid.UUID:
        async with sessionmaker_of(app)() as session:
            role = (
                await session.scalars(select(Role).where(Role.name == role_name))
            ).one()
            user = User(
                email=email,
                password_hash=hash_password(password),
                is_active=is_active,
                role=role,
                groups=await _get_or_create_groups(session, groups or []),
            )
            session.add(user)
            await session.commit()
            bloom = app.extensions.get("suite_email_bloom")
            if bloom is not None:
                bloom.add(user.email)
            return user.id

    return run(_create())
