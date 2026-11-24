"""Server-side sessions stored in Redis, read through a small adapter."""

import secrets
import uuid
from typing import Protocol

from pydantic import ValidationError
from redis import Redis

from app.core.schemas import ApiModel

SESSION_COOKIE = "session"
SESSION_TTL_SECONDS = 8 * 60 * 60
REMEMBER_TTL_SECONDS = 30 * 24 * 60 * 60  # "keep me signed in"


class SessionData(ApiModel):
    """What a session holds: who is signed in and their CSRF token."""

    user_id: uuid.UUID
    csrf_token: str


class SessionStore(Protocol):
    """Access to values kept server-side: sessions and CSRF tokens."""

    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None: ...

    def delete(self, *keys: str) -> None: ...

    def add_member(self, key: str, member: str, ttl_seconds: int) -> None: ...

    def members(self, key: str) -> frozenset[str]: ...


class RedisSessionStore:
    """SessionStore backed by Redis."""

    def __init__(self, client: Redis) -> None:
        self._client = client

    @classmethod
    def from_url(cls, url: str) -> "RedisSessionStore":
        """Build the store from a redis:// URL (connects lazily)."""
        return cls(Redis.from_url(url, decode_responses=True))

    def get(self, key: str) -> str | None:
        value = self._client.get(key)
        return value if isinstance(value, str) else None

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._client.set(key, value, ex=ttl_seconds)

    def delete(self, *keys: str) -> None:
        if keys:
            self._client.delete(*keys)

    def add_member(self, key: str, member: str, ttl_seconds: int) -> None:
        pipe = self._client.pipeline()
        pipe.sadd(key, member)
        pipe.expire(key, ttl_seconds)
        pipe.execute()

    def members(self, key: str) -> frozenset[str]:
        value = self._client.smembers(key)
        return (
            frozenset(str(item) for item in value)
            if isinstance(value, set)
            else frozenset()
        )

    def incr(self, key: str, ttl_seconds: int) -> int:
        """Count one more event; the window starts with the first one."""
        self._client.set(key, 0, ex=ttl_seconds, nx=True)
        value = self._client.incr(key)
        return value if isinstance(value, int) else 0

    def ttl(self, key: str) -> int:
        value = self._client.ttl(key)
        return value if isinstance(value, int) else -2


def session_key(session_id: str) -> str:
    """Redis key of a session id."""
    return f"session:{session_id}"


def user_sessions_key(user_id: uuid.UUID) -> str:
    """Redis key of the set of session ids of one user."""
    return f"user_sessions:{user_id}"


def session_ttl(remember: bool) -> int:
    """Lifetime in seconds of a session, for the store and for the cookie."""
    return REMEMBER_TTL_SECONDS if remember else SESSION_TTL_SECONDS


def create_session(
    store: SessionStore, user_id: uuid.UUID, remember: bool = False
) -> str:
    """Store a new session with its own CSRF token; return its id."""
    session_id = secrets.token_urlsafe(32)
    data = SessionData(user_id=user_id, csrf_token=secrets.token_urlsafe(32))
    store.set(
        session_key(session_id),
        data.model_dump_json(by_alias=True),
        session_ttl(remember),
    )
    # The index lives as long as the longest session, so a short one never cuts it.
    store.add_member(user_sessions_key(user_id), session_id, REMEMBER_TTL_SECONDS)
    return session_id


def delete_session(store: SessionStore, session_id: str) -> None:
    """Delete one session."""
    # shortcut: the id stays in the user's index set until it expires with the
    # last session; harmless, since revoking a deleted key is a no-op.
    store.delete(session_key(session_id))


def revoke_user_sessions(store: SessionStore, user_id: uuid.UUID) -> None:
    """Delete every session of the user at once."""
    index = user_sessions_key(user_id)
    store.delete(*(session_key(sid) for sid in store.members(index)), index)


def load_session(store: SessionStore, session_id: str | None) -> SessionData | None:
    """Return the stored session, or None when missing or unreadable."""
    if not session_id:
        return None
    raw = store.get(session_key(session_id))
    if raw is None:
        return None
    try:
        return SessionData.model_validate_json(raw)
    except ValidationError:
        return None
