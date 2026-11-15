"""Server-side Suite sessions stored in Redis, read through a small adapter."""

import uuid
from typing import Protocol

from pydantic import ValidationError
from redis import Redis

from app.core.schemas import ApiModel

SESSION_COOKIE = "session"


class SessionData(ApiModel):
    """What a Suite session holds: who is signed in and their CSRF token."""

    user_id: uuid.UUID
    csrf_token: str


class SessionStore(Protocol):
    """Access to values kept server-side: sessions and CSRF tokens."""

    def get(self, key: str) -> str | None: ...

    def set(self, key: str, value: str, ttl_seconds: int) -> None: ...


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


def session_key(session_id: str) -> str:
    """Redis key of a Suite session id."""
    return f"suite:session:{session_id}"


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
