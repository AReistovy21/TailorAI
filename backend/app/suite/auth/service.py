"""Suite login: credential check, failed-attempt limits and session creation."""

import secrets
from functools import cache
from typing import Protocol

from flask import current_app, has_app_context
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.bloom import EmailBloomFilter
from app.core.errors import NotAuthenticatedError, TooManyRequestsError
from app.core.security import hash_password, verify_password
from app.core.sessions import SessionStore, create_session
from app.core.totp import verify_totp_code
from app.suite.auth.schemas import LoginRequest
from app.suite.privacy.service import record_auth_event
from app.suite.users import service as users
from app.suite.users.models import User

MAX_FAILED_ATTEMPTS = 5
ATTEMPT_WINDOW_SECONDS = 15 * 60


class AttemptCounter(Protocol):
    """Counters that expire a fixed time after their first increment."""

    def get(self, key: str) -> str | None: ...

    def incr(self, key: str, ttl_seconds: int) -> int: ...

    def ttl(self, key: str) -> int: ...


class LoginStore(SessionStore, AttemptCounter, Protocol):
    """What login needs from Redis: sessions and attempt counters."""


@cache
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(16))


def _attempt_keys(ip: str, email: str) -> tuple[str, str]:
    return f"suite:login_failures:ip:{ip}", f"suite:login_failures:email:{email}"


async def login(
    session: AsyncSession, store: LoginStore, data: LoginRequest, ip: str
) -> tuple[User, str]:
    """Return the user and a new session id, or refuse without saying why."""
    keys = _attempt_keys(ip, data.email)
    _ensure_not_blocked(store, keys)
    bloom = (
        current_app.extensions.get("suite_email_bloom") if has_app_context() else None
    )
    if isinstance(bloom, EmailBloomFilter) and not bloom.might_contain(data.email):
        user = None
    else:
        user = await users.get_user_by_email(session, data.email)
    # Hash even for an unknown email so the response time does not reveal it.
    is_valid = verify_password(
        data.password, user.password_hash if user else _dummy_hash()
    )
    if user is None or not user.is_active or not is_valid:
        for key in keys:
            store.incr(key, ATTEMPT_WINDOW_SECONDS)
        await record_auth_event(
            session,
            event="login_failed",
            email=data.email,
            ip_address=ip,
            user_id=user.id if user is not None else None,
        )
        raise NotAuthenticatedError("invalid_credentials", "Invalid email or password")
    air_gapped = (
        bool(current_app.extensions["suite_settings"].air_gapped)
        if has_app_context() and "suite_settings" in current_app.extensions
        else False
    )
    if user.totp_enabled and not air_gapped:
        if not data.totp_code:
            raise NotAuthenticatedError(
                "totp_required", "Two-factor authentication code required"
            )
        if not user.totp_secret or not verify_totp_code(
            user.totp_secret, data.totp_code
        ):
            await record_auth_event(
                session,
                event="login_failed_2fa",
                email=user.email,
                ip_address=ip,
                user_id=user.id,
            )
            raise NotAuthenticatedError(
                "invalid_totp", "Invalid two-factor authentication code"
            )
    await record_auth_event(
        session,
        event="login_success",
        email=user.email,
        ip_address=ip,
        user_id=user.id,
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
