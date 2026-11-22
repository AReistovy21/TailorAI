"""Email codes of sign-up: issue, limit sends, check with an attempt limit."""

import hashlib
import hmac
import secrets
import uuid

from app.core.auth.stores import AttemptCounter, LoginStore
from app.core.errors import TooManyRequestsError, UnprocessableError

CODE_TTL_SECONDS = 10 * 60
MAX_CODE_ATTEMPTS = 5
MAX_SENDS = 3
SEND_WINDOW_SECONDS = 15 * 60


def code_key(user_id: uuid.UUID) -> str:
    return f"verify_code:{user_id}"


def _attempts_key(user_id: uuid.UUID) -> str:
    return f"verify_attempts:{user_id}"


def _sends_key(user_id: uuid.UUID) -> str:
    return f"verify_sends:{user_id}"


def _digest(user_id: uuid.UUID, code: str) -> str:
    return hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()


def _ensure_below(counter: AttemptCounter, key: str, limit: int) -> None:
    if int(counter.get(key) or 0) >= limit:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many attempts, try again later",
            retry_after=max(counter.ttl(key), 1),
        )


def issue_code(store: LoginStore, user_id: uuid.UUID) -> str:
    """Create a new 6-digit code (replacing any old one); only its hash is kept."""
    _ensure_below(store, _sends_key(user_id), MAX_SENDS)
    store.incr(_sends_key(user_id), SEND_WINDOW_SECONDS)
    code = f"{secrets.randbelow(10**6):06d}"
    store.set(code_key(user_id), _digest(user_id, code), CODE_TTL_SECONDS)
    store.delete(_attempts_key(user_id))
    return code


def check_code(store: LoginStore, user_id: uuid.UUID, code: str) -> None:
    """Accept the code once; wrong, expired or too many tries raise."""
    _ensure_below(store, _attempts_key(user_id), MAX_CODE_ATTEMPTS)
    expected = store.get(code_key(user_id))
    if expected is None or not hmac.compare_digest(expected, _digest(user_id, code)):
        store.incr(_attempts_key(user_id), CODE_TTL_SECONDS)
        raise UnprocessableError("invalid_code", "The code is wrong or has expired")
    store.delete(code_key(user_id), _attempts_key(user_id))
