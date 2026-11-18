"""Signup, login with attempt limits, and user lookup."""

import secrets
import uuid
from functools import cache
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.models import User
from app.core.auth.schemas import LoginRequest, SignupRequest
from app.core.errors import (
    ConflictError,
    NotAuthenticatedError,
    TooManyRequestsError,
)
from app.core.security import hash_password, verify_password
from app.core.sessions import SessionStore, create_session

MAX_FAILED_ATTEMPTS = 5
ATTEMPT_WINDOW_SECONDS = 15 * 60


class AttemptCounter(Protocol):
    """Counters that expire a fixed time after their first increment."""

    def get(self, key: str) -> str | None: ...

    def incr(self, key: str, ttl_seconds: int) -> int: ...

    def ttl(self, key: str) -> int: ...


class LoginStore(SessionStore, AttemptCounter, Protocol):
    """What login needs from Redis: sessions and attempt counters."""


_EMAIL_TAKEN = ("email_taken", "A user with this email already exists")


@cache
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(16))


def _attempt_keys(ip: str, email: str) -> tuple[str, str]:
    return f"login_failures:ip:{ip}", f"login_failures:email:{email}"


async def get_user_by_id(session: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await session.scalar(select(User).where(User.id == user_id))


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(
        select(User).where(func.lower(User.email) == email.lower())
    )


async def signup(
    session: AsyncSession, store: LoginStore, data: SignupRequest
) -> tuple[User, str]:
    if await get_user_by_email(session, data.email) is not None:
        raise ConflictError(*_EMAIL_TAKEN)
    user = User(email=data.email, password_hash=hash_password(data.password))
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        raise ConflictError(*_EMAIL_TAKEN) from error
    await session.refresh(user)
    return user, create_session(store, user.id)


async def login(
    session: AsyncSession, store: LoginStore, data: LoginRequest, ip: str
) -> tuple[User, str]:
    keys = _attempt_keys(ip, data.email)
    _ensure_not_blocked(store, keys)
    user = await get_user_by_email(session, data.email)
    is_valid = verify_password(
        data.password, user.password_hash if user else _dummy_hash()
    )
    if user is None or not is_valid:
        for key in keys:
            store.incr(key, ATTEMPT_WINDOW_SECONDS)
        raise NotAuthenticatedError("invalid_credentials", "Invalid email or password")
    return user, create_session(store, user.id)


def _ensure_not_blocked(counter: AttemptCounter, keys: tuple[str, ...]) -> None:
    for key in keys:
        if int(counter.get(key) or 0) >= MAX_FAILED_ATTEMPTS:
            raise TooManyRequestsError(
                "too_many_attempts",
                "Too many failed login attempts, try again later",
                retry_after=max(counter.ttl(key), 1),
            )
