"""Signup with an emailed code, login with attempt limits, and user lookup."""

import asyncio
import logging
import secrets
import uuid
from datetime import UTC, datetime
from functools import cache

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.models import User
from app.core.auth.schemas import LoginRequest, SignupRequest, VerifyEmailRequest
from app.core.auth.stores import AttemptCounter, LoginStore
from app.core.auth.verification import (
    CODE_TTL_SECONDS,
    check_code,
    issue_code,
    reserve_send,
)
from app.core.errors import (
    ConflictError,
    NotAuthenticatedError,
    PermissionDeniedError,
    ServiceUnavailableError,
    TooManyRequestsError,
    UnprocessableError,
)
from app.core.mail import Mailer
from app.core.security import hash_password, verify_password
from app.core.sessions import create_session

MAX_FAILED_ATTEMPTS = 5
ATTEMPT_WINDOW_SECONDS = 15 * 60

logger = logging.getLogger(__name__)

_EMAIL_TAKEN = ("email_taken", "A user with this email already exists")
_INVALID_CODE = ("invalid_code", "The code is wrong or has expired")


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
    session: AsyncSession, store: LoginStore, mailer: Mailer, data: SignupRequest
) -> User:
    """Create the account unverified and email its code; no session yet."""
    user = await get_user_by_email(session, data.email)
    if user is not None and user.email_verified_at is not None:
        raise ConflictError(*_EMAIL_TAKEN)
    reserve_send(store, data.email)
    if user is None:
        user = User(email=data.email, password_hash=hash_password(data.password))
        session.add(user)
        try:
            await session.commit()
        except IntegrityError as error:
            raise ConflictError(*_EMAIL_TAKEN) from error
        await session.refresh(user)
    # An account still waiting for its code keeps its first password: a second
    # signup with the same email must not be able to change it.
    await _send_code(mailer, user.email, issue_code(store, user.id))
    return user


async def verify_email(
    session: AsyncSession, store: LoginStore, data: VerifyEmailRequest
) -> tuple[User, str]:
    """Check the emailed code, mark the account verified and sign it in."""
    user = await get_user_by_email(session, data.email)
    if user is None or user.email_verified_at is not None:
        raise UnprocessableError(*_INVALID_CODE)
    check_code(store, user.id, data.code)
    user.email_verified_at = datetime.now(UTC)
    await session.commit()
    await session.refresh(user)
    return user, create_session(store, user.id)


async def resend_code(
    session: AsyncSession, store: LoginStore, mailer: Mailer, email: str
) -> None:
    """Email a new code; always ends quietly, so it reveals nothing about the email."""
    try:
        reserve_send(store, email)
    except TooManyRequestsError:
        return
    user = await get_user_by_email(session, email)
    if user is None or user.email_verified_at is not None:
        return
    try:
        await _send_code(mailer, user.email, issue_code(store, user.id))
    except ServiceUnavailableError:
        return  # already logged; a visible failure would reveal the account exists


async def _send_code(mailer: Mailer, to: str, code: str) -> None:
    minutes = CODE_TTL_SECONDS // 60
    body = (
        f"Your TailorAI verification code is {code}. It expires in {minutes} "
        "minutes. If you did not sign up, ignore this email."
    )
    subject = "Your TailorAI verification code"
    try:
        await asyncio.to_thread(mailer.send, to, subject, body)
    except OSError as error:
        logger.warning("Verification email failed: %s", type(error).__name__)
        raise ServiceUnavailableError(
            "mail_unavailable", "Could not send the email, try again later"
        ) from error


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
    if user.email_verified_at is None:
        raise PermissionDeniedError(
            "email_not_verified", "Enter the code we emailed you first"
        )
    return user, create_session(store, user.id)


def _ensure_not_blocked(counter: AttemptCounter, keys: tuple[str, ...]) -> None:
    for key in keys:
        if int(counter.get(key) or 0) >= MAX_FAILED_ATTEMPTS:
            raise TooManyRequestsError(
                "too_many_attempts",
                "Too many failed login attempts, try again later",
                retry_after=max(counter.ttl(key), 1),
            )
