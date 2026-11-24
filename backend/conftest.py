"""Shared fixtures: a migrated Core test database, a fake session store, logins."""

import asyncio
import os
import re
import secrets
import uuid
from collections.abc import Callable, Coroutine, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.models import User
from app.core.auth.oauth_providers import OAuthError, OAuthProfile
from app.core.security import hash_password
from app.core.sessions import SESSION_COOKIE, SessionData, session_key
from app.core.settings import Settings
from app.db.core import build_core_sessionmaker
from app.main import create_app

ALLOWED_ORIGIN = "http://localhost:5173"
BACKEND_DIR = Path(__file__).resolve().parent
TABLES = "jobs, users"


def run[T](coro: Coroutine[object, object, T]) -> T:
    """Run one coroutine to completion from a synchronous test."""
    return asyncio.run(coro)


def alembic_config() -> Config:
    """The Alembic config of the Core database environment."""
    return Config(str(BACKEND_DIR / "alembic.ini"), ini_section="core")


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
        self.ttls[key] = ttl_seconds

    def delete(self, *keys: str) -> None:
        for key in keys:
            self.values.pop(key, None)
            self.sets.pop(key, None)

    def add_member(self, key: str, member: str, ttl_seconds: int) -> None:
        self.sets.setdefault(key, set()).add(member)
        self.ttls[key] = ttl_seconds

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


@dataclass(frozen=True)
class SentMail:
    to: str
    subject: str
    body: str


@dataclass
class FakeMailer:
    """Collects the mails the app would send; `fail` simulates a mail outage."""

    sent: list[SentMail] = field(default_factory=list)
    fail: bool = False

    def send(self, to: str, subject: str, body: str) -> None:
        if self.fail:
            raise OSError("smtp down")
        self.sent.append(SentMail(to, subject, body))

    def last_code(self) -> str:
        match = re.search(r"\b\d{6}\b", self.sent[-1].body)
        assert match is not None
        return match.group()


@pytest.fixture
def mailer() -> FakeMailer:
    return FakeMailer()


@dataclass
class FakeOAuthProvider:
    """Stands in for Google or GitHub: no network, the profile is set by the test."""

    profile: OAuthProfile = field(
        default_factory=lambda: OAuthProfile("sub-1", "oauth@fit.io", True)
    )
    calls: list[tuple[str, str, str]] = field(default_factory=list)

    def authorization_url(
        self, redirect_uri: str, state: str, code_challenge: str
    ) -> str:
        query = urlencode(
            {"state": state, "challenge": code_challenge, "redirect": redirect_uri}
        )
        return f"https://idp.example/authorize?{query}"

    def fetch_profile(
        self, code: str, redirect_uri: str, code_verifier: str
    ) -> OAuthProfile:
        self.calls.append((code, redirect_uri, code_verifier))
        if code == "bad":
            raise OAuthError("the provider refused the code")
        return self.profile


@pytest.fixture
def oauth_provider() -> FakeOAuthProvider:
    return FakeOAuthProvider()


@pytest.fixture(scope="session")
def core_database_url() -> str:
    url = os.environ.get("TEST_CORE_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_CORE_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["CORE_DATABASE_URL"] = url
    os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
    os.environ.setdefault("ALLOWED_ORIGIN", ALLOWED_ORIGIN)
    command.upgrade(alembic_config(), "head")
    return url


class _InlineExecutor:
    """Runs submitted mail jobs at once, so tests can read the mailer right after."""

    def submit(self, fn: Callable[[], None]) -> None:
        fn()


@pytest.fixture(autouse=True)
def inline_mail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.core.auth.service._MAIL_POOL", _InlineExecutor())


@pytest.fixture
def session_store() -> FakeSessionStore:
    return FakeSessionStore()


@pytest.fixture
def app(
    core_database_url: str,
    session_store: FakeSessionStore,
    mailer: FakeMailer,
    oauth_provider: FakeOAuthProvider,
) -> Iterator[Flask]:
    settings = Settings(
        core_database_url=core_database_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        hf_token_key=Fernet.generate_key().decode(),
    )
    run(_truncate(settings))
    yield create_app(
        settings,
        session_store=session_store,
        mailer=mailer,
        oauth_providers={"google": oauth_provider},
        hf_token_validator=lambda token: token.startswith("hf_"),
    )


async def _truncate(settings: Settings) -> None:
    async with build_core_sessionmaker(settings.core_database_url)() as session:
        await session.execute(text(f"TRUNCATE {TABLES} CASCADE"))
        await session.commit()


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


def sessionmaker_of(app: Flask) -> async_sessionmaker[AsyncSession]:
    maker: async_sessionmaker[AsyncSession] = app.extensions["core_sessionmaker"]
    return maker


@dataclass(frozen=True)
class Login:
    user_id: uuid.UUID
    csrf: str

    @property
    def headers(self) -> dict[str, str]:
        return {"X-CSRF-Token": self.csrf}


LoginFactory = Callable[..., Login]


@pytest.fixture
def login(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> LoginFactory:
    """Log the client in as a new user."""

    def _login() -> Login:
        user_id = create_user(app, f"{uuid.uuid4().hex[:12]}@example.com", "x" * 12)
        return sign_in(client, session_store, user_id)

    return _login


def sign_in(client: FlaskClient, store: FakeSessionStore, user_id: uuid.UUID) -> Login:
    """Store a server-side session for the user and send its cookie."""
    session_id, csrf = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    store.put(session_id, SessionData(user_id=user_id, csrf_token=csrf))
    client.set_cookie(SESSION_COOKIE, session_id)
    return Login(user_id=user_id, csrf=csrf)


def create_user(app: Flask, email: str, password: str) -> uuid.UUID:
    """Create a user with a real password hash; return the user id."""

    async def _create() -> uuid.UUID:
        async with sessionmaker_of(app)() as session:
            user = User(
                email=email,
                password_hash=hash_password(password),
                email_verified_at=datetime.now(UTC),
            )
            session.add(user)
            await session.commit()
            return user.id

    return run(_create())
