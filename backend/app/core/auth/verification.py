"""Email codes of sign-up: issue, limit sends, check with an attempt limit."""

import hashlib
import hmac
import secrets
import uuid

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


def check_code(store: LoginStore, user_id: uuid.UUID, code: str) -> None:
    """Accept the code once; wrong, expired or too many tries raise."""
    # Count first: INCR is atomic, so parallel guesses cannot slip past the limit.
    attempts = store.incr(_attempts_key(user_id), CODE_TTL_SECONDS)
    if attempts > MAX_CODE_ATTEMPTS:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(store.ttl(_attempts_key(user_id)), 1),
        )
    expected = store.get(code_key(user_id))
    if expected is None or not hmac.compare_digest(expected, _digest(user_id, code)):
        raise UnprocessableError("invalid_code", "The code is wrong or has expired")
    store.delete(code_key(user_id), _attempts_key(user_id))
