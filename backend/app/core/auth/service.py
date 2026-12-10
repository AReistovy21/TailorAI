"""Signup with an emailed code, login with attempt limits, and user lookup."""

import asyncio
import logging
import secrets
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import cache, partial

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth.models import User
from app.core.auth.schemas import (
    LoginRequest,
    ResetPasswordRequest,
    SignupRequest,
    VerifyEmailRequest,
)
from app.core.auth.stores import AttemptCounter, LoginStore
from app.core.auth.verification import (
    CODE_TTL_SECONDS,
    RESET,
    VERIFY,
    check_code,
    issue_code,
    reject_unknown,
    reserve_send,
)
from app.core.errors import (
    ConflictError,
    NotAuthenticatedError,
    NotFoundError,
    PermissionDeniedError,
    ServiceUnavailableError,
    TooManyRequestsError,
)
from app.core.mail import Mailer
from app.core.security import hash_password, verify_password
from app.core.sessions import create_session, revoke_user_sessions
from app.files import sharing

MAX_FAILED_ATTEMPTS = 5
ATTEMPT_WINDOW_SECONDS = 15 * 60

logger = logging.getLogger(__name__)

# Quiet flows (resend, forgot password) send in the background: waiting for SMTP
# only when the account exists would let response time reveal it.
_MAIL_POOL = ThreadPoolExecutor(max_workers=2, thread_name_prefix="mail")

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
    session: AsyncSession,
    store: LoginStore,
    mailer: Mailer,
    data: SignupRequest,
    allowed: frozenset[str] | None = None,
) -> User:
    """Create the account unverified and email its code; no session yet.

    `allowed` is the invite list of a public deployment (None: open sign-up)."""
    if allowed is not None and data.email.lower() not in allowed:
        raise PermissionDeniedError("signup_closed", "Sign-up is by invitation only.")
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


NOTICE_WINDOW_SECONDS = 24 * 3600
MAX_NOTICES_PER_HOUR = 20


def notify_admins(
    store: LoginStore, mailer: Mailer, admins: frozenset[str], email: str
) -> None:
    """Tell the owners that `email` waits for approval, once a day per address."""
    if not admins:
        return
    # Per address once a day, and a global cap so a flood of sign-ups cannot burn
    # the mail quota that real verification codes need.
    if store.incr(f"admin_notice:{email}", NOTICE_WINDOW_SECONDS) > 1:
        return
    if store.incr("admin_notice:all", 3600) > MAX_NOTICES_PER_HOUR:
        return
    for admin in sorted(admins):
        _MAIL_POOL.submit(partial(_notify, mailer, admin, email))


def _notify(mailer: Mailer, admin: str, email: str) -> None:
    try:
        mailer.send(
            admin,
            "An account is waiting for your approval on TailorAI",
            f"{email} verified their email and waits for your approval. "
            "Open the Approvals page in TailorAI to let them in.",
        )
    except OSError as error:
        logger.warning("Approval notice failed: %s", type(error).__name__)


def ensure_approved(user: User, requires_approval: bool) -> None:
    """Refuse the sign-in of an account the owner has not approved yet."""
    if requires_approval and user.approved_at is None:
        raise PermissionDeniedError(
            "pending_approval", "Your account is waiting for approval."
        )


async def list_pending(session: AsyncSession) -> list[User]:
    """Verified accounts still waiting for the owner, oldest first."""
    rows = await session.scalars(
        select(User)
        .where(User.approved_at.is_(None), User.email_verified_at.is_not(None))
        .order_by(User.created_at)
    )
    return list(rows)


async def approve_user(
    session: AsyncSession, email: str, admins: frozenset[str] = frozenset()
) -> User:
    """Let the account with this email in (owner action, from the server).

    An owner account gets an unusable password: someone may have pre-registered the
    email with a password they know, so the owner sets a new one with "forgot
    password" (which proves the email) before using the Approvals page."""
    user = await get_user_by_email(session, email)
    if user is None or user.email_verified_at is None:
        # Approving an unverified row could hand it to whoever pre-registered it.
        raise NotFoundError("user_not_found", "No verified account has this email.")
    user.approved_at = datetime.now(UTC)
    if user.email.lower() in admins:
        user.password_hash = hash_password(secrets.token_urlsafe(32))
    await session.commit()
    return user


async def verify_email(
    session: AsyncSession,
    store: LoginStore,
    data: VerifyEmailRequest,
    requires_approval: bool = False,
    on_pending: Callable[[str], None] | None = None,
) -> tuple[User, str]:
    """Check the emailed code, mark the account verified and sign it in."""
    user = await get_user_by_email(session, data.email)
    if user is None or user.email_verified_at is not None:
        reject_unknown(store, data.email)
    check_code(store, user.id, data.code)
    user.email_verified_at = datetime.now(UTC)
    await sharing.convert_invites(session, user)
    await session.commit()
    await session.refresh(user)
    if requires_approval and user.approved_at is None and on_pending:
        on_pending(user.email)
    ensure_approved(user, requires_approval)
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
    _send_later(mailer, user.email, issue_code(store, user.id), VERIFY)


async def forgot_password(
    session: AsyncSession, store: LoginStore, mailer: Mailer, email: str
) -> None:
    """Email a reset code; ends quietly, so it reveals nothing about the email."""
    try:
        reserve_send(store, email, RESET)
    except TooManyRequestsError:
        return
    user = await get_user_by_email(session, email)
    if user is None or user.email_verified_at is None:
        return
    _send_later(mailer, user.email, issue_code(store, user.id, RESET), RESET)


async def reset_password(
    session: AsyncSession, store: LoginStore, data: ResetPasswordRequest
) -> None:
    """Check the reset code, set the new password and end every session."""
    user = await get_user_by_email(session, data.email)
    if user is None or user.email_verified_at is None:
        reject_unknown(store, data.email, RESET)
    check_code(store, user.id, data.code, RESET)
    user.password_hash = hash_password(data.new_password)
    await session.commit()
    revoke_user_sessions(store, user.id)


def _compose(code: str, purpose: str) -> tuple[str, str]:
    minutes = CODE_TTL_SECONDS // 60
    if purpose == RESET:
        return (
            "Your TailorAI password reset code",
            f"Your TailorAI password reset code is {code}. It expires in {minutes} "
            "minutes. If you did not ask for it, ignore this email.",
        )
    return (
        "Your TailorAI verification code",
        f"Your TailorAI verification code is {code}. It expires in {minutes} "
        "minutes. If you did not sign up, ignore this email.",
    )


def _deliver(mailer: Mailer, to: str, code: str, purpose: str) -> None:
    subject, body = _compose(code, purpose)
    try:
        mailer.send(to, subject, body)
    except OSError as error:
        logger.warning("Code email failed: %s", type(error).__name__)
        raise ServiceUnavailableError(
            "mail_unavailable", "Could not send the email, try again later"
        ) from error


def _send_later(mailer: Mailer, to: str, code: str, purpose: str) -> None:
    def _run() -> None:
        try:
            _deliver(mailer, to, code, purpose)
        except ServiceUnavailableError:
            return  # already logged; the caller must not learn the account exists

    _MAIL_POOL.submit(_run)


async def _send_code(mailer: Mailer, to: str, code: str, purpose: str = VERIFY) -> None:
    await asyncio.to_thread(_deliver, mailer, to, code, purpose)


async def login(
    session: AsyncSession,
    store: LoginStore,
    data: LoginRequest,
    ip: str,
    requires_approval: bool = False,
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
    ensure_approved(user, requires_approval)
    return user, create_session(store, user.id, data.remember_me)


def _ensure_not_blocked(counter: AttemptCounter, keys: tuple[str, ...]) -> None:
    for key in keys:
        if int(counter.get(key) or 0) >= MAX_FAILED_ATTEMPTS:
            raise TooManyRequestsError(
                "too_many_attempts",
                "Too many failed login attempts, try again later",
                retry_after=max(counter.ttl(key), 1),
            )
