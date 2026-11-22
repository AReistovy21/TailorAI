"""What authentication needs from Redis."""

from typing import Protocol

from app.core.sessions import SessionStore


class AttemptCounter(Protocol):
    """Counters that expire a fixed time after their first increment."""

    def get(self, key: str) -> str | None: ...

    def incr(self, key: str, ttl_seconds: int) -> int: ...

    def ttl(self, key: str) -> int: ...


class LoginStore(SessionStore, AttemptCounter, Protocol):
    """Sessions, attempt counters and the values behind sign-up codes."""
