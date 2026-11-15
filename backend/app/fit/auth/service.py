"""Tailor-Fit signup, login, and user lookup."""

import secrets
import uuid
from functools import cache

from flask import current_app, has_app_context
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.bloom import EmailBloomFilter
from app.core.errors import (
    ConflictError,
    NotAuthenticatedError,
    TooManyRequestsError,
)
from app.core.security import hash_password, verify_password
from app.fit.auth.csrf import create_fit_session
from app.fit.auth.schemas import FitLoginRequest, FitSignupRequest
from app.fit.models import FitUser
from app.suite.auth.service import (
    ATTEMPT_WINDOW_SECONDS,
    MAX_FAILED_ATTEMPTS,
    AttemptCounter,
    LoginStore,
)

_EMAIL_TAKEN = ("email_taken", "A user with this email already exists")


@cache
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(16))


def _attempt_keys(ip: str, email: str) -> tuple[str, str]:
    return f"fit:login_failures:ip:{ip}", f"fit:login_failures:email:{email}"


async def get_fit_user_by_id(
    session: AsyncSession, user_id: uuid.UUID
) -> FitUser | None:
    return await session.scalar(select(FitUser).where(FitUser.id == user_id))


async def get_fit_user_by_email(
    session: AsyncSession, email: str
) -> FitUser | None:
    return await session.scalar(
        select(FitUser).where(func.lower(FitUser.email) == email.lower())
    )


async def signup(
    session: AsyncSession, store: LoginStore, data: FitSignupRequest
) -> tuple[FitUser, str]:
    if await get_fit_user_by_email(session, data.email) is not None:
        raise ConflictError(*_EMAIL_TAKEN)
    user = FitUser(email=data.email, password_hash=hash_password(data.password))
    session.add(user)
    try:
        await session.commit()
    except IntegrityError as error:
        raise ConflictError(*_EMAIL_TAKEN) from error
    await session.refresh(user)
    if has_app_context():
        bloom = current_app.extensions.get("fit_email_bloom")
        if isinstance(bloom, EmailBloomFilter):
            bloom.add(user.email)
    return user, create_fit_session(store, user.id)


async def login(
    session: AsyncSession, store: LoginStore, data: FitLoginRequest, ip: str
) -> tuple[FitUser, str]:
    keys = _attempt_keys(ip, data.email)
    _ensure_not_blocked(store, keys)
    bloom = (
        current_app.extensions.get("fit_email_bloom") if has_app_context() else None
    )
    if isinstance(bloom, EmailBloomFilter) and not bloom.might_contain(data.email):
        user = None
    else:
        user = await get_fit_user_by_email(session, data.email)
    is_valid = verify_password(
        data.password, user.password_hash if user else _dummy_hash()
    )
    if user is None or not is_valid:
        for key in keys:
            store.incr(key, ATTEMPT_WINDOW_SECONDS)
        raise NotAuthenticatedError("invalid_credentials", "Invalid email or password")
    return user, create_fit_session(store, user.id)


def _ensure_not_blocked(counter: AttemptCounter, keys: tuple[str, ...]) -> None:
    for key in keys:
        if int(counter.get(key) or 0) >= MAX_FAILED_ATTEMPTS:
            raise TooManyRequestsError(
                "too_many_attempts",
                "Too many failed login attempts, try again later",
                retry_after=max(counter.ttl(key), 1),
            )
