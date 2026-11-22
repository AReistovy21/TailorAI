"""Email codes of sign-up: issue, limit sends, check with an attempt limit."""

import hashlib
import hmac
import secrets
import uuid
from typing import NoReturn

from app.core.auth.stores import LoginStore
from app.core.errors import TooManyRequestsError, UnprocessableError

CODE_TTL_SECONDS = 10 * 60
MAX_CODE_ATTEMPTS = 5
MAX_SENDS = 3
SEND_WINDOW_SECONDS = 15 * 60


def code_key(user_id: uuid.UUID) -> str:
    return f"verify_code:{user_id}"


def _attempts_key(user_id: uuid.UUID) -> str:
    return f"verify_attempts:{user_id}"


def _sends_key(email: str) -> str:
    return f"verify_sends:{email}"


def _digest(user_id: uuid.UUID, code: str) -> str:
    return hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()


def reserve_send(store: LoginStore, email: str) -> None:
    """Count one code email for this address, whether or not an account exists.

    Counted per address, not per user, so the limit itself says nothing about
    which emails have an account.
    """
    sends = store.incr(_sends_key(email), SEND_WINDOW_SECONDS)
    if sends > MAX_SENDS:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(store.ttl(_sends_key(email)), 1),
        )


def issue_code(store: LoginStore, user_id: uuid.UUID) -> str:
    """Create a new 6-digit code (replacing any old one); only its hash is kept.

    The attempt counter is not reset: guesses count for the whole window.
    """
    code = f"{secrets.randbelow(10**6):06d}"
    store.set(code_key(user_id), _digest(user_id, code), CODE_TTL_SECONDS)
    return code


def _count_attempt(store: LoginStore, key: str) -> int:
    """Count one guess; return how many are left, or raise when none are."""
    # INCR is atomic, so parallel guesses cannot slip past the limit.
    attempts = store.incr(key, CODE_TTL_SECONDS)
    if attempts > MAX_CODE_ATTEMPTS:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(store.ttl(key), 1),
        )
    return MAX_CODE_ATTEMPTS - attempts


def _wrong_code(attempts_remaining: int) -> UnprocessableError:
    # One answer for wrong, expired and unknown: it must not reveal the account.
    error = UnprocessableError("invalid_code", "The code is wrong or has expired")
    error.extra = {"attemptsRemaining": attempts_remaining}
    return error


def check_code(store: LoginStore, user_id: uuid.UUID, code: str) -> None:
    """Accept the code once; wrong, expired or too many tries raise."""
    remaining = _count_attempt(store, _attempts_key(user_id))
    expected = store.get(code_key(user_id))
    if expected is None or not hmac.compare_digest(expected, _digest(user_id, code)):
        raise _wrong_code(remaining)
    store.delete(code_key(user_id), _attempts_key(user_id))


def reject_unknown(store: LoginStore, email: str) -> NoReturn:
    """Answer a guess for an email with nothing to verify exactly like a wrong code.

    It keeps the same attempt budget per address (hashed, so no plain email is
    stored), so the reply cannot tell an unknown email from a real one.
    """
    digest = hashlib.sha256(email.lower().encode()).hexdigest()
    raise _wrong_code(_count_attempt(store, f"verify_attempts_email:{digest}"))
