"""Access control of agent routes: a machine token, not a login session or CSRF."""

from collections.abc import Awaitable, Callable
from functools import wraps

from flask import current_app, g, request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.auth.stores import AttemptCounter
from app.core.errors import (
    NotAuthenticatedError,
    ServiceUnavailableError,
    TooManyRequestsError,
)
from app.lab.machines.agent_api.service import (
    AgentMachine,
    PayloadTooLargeError,
    authenticate,
)

MAX_FAILED_ATTEMPTS = 10
ATTEMPT_WINDOW_SECONDS = 15 * 60
MAX_BODY_BYTES = 1024 * 1024
MAX_TOKEN_LENGTH = 200

type View[**P, R] = Callable[P, Awaitable[R]]


def lab_sessions() -> async_sessionmaker[AsyncSession]:
    """The Lab session factory; agents need the Lab database."""
    maker: async_sessionmaker[AsyncSession] | None = current_app.extensions.get(
        "lab_sessionmaker"
    )
    if maker is None:
        raise ServiceUnavailableError(
            "lab_database_unavailable", "The Lab database is not configured."
        )
    return maker


def _bearer() -> str | None:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    token = token.strip()
    if scheme.lower() != "bearer" or not token or len(token) > MAX_TOKEN_LENGTH:
        return None
    return token


def _ensure_not_blocked(counter: AttemptCounter, key: str) -> None:
    if int(counter.get(key) or 0) >= MAX_FAILED_ATTEMPTS:
        raise TooManyRequestsError(
            "too_many_attempts",
            "Too many failed attempts, try again later",
            retry_after=max(counter.ttl(key), 1),
        )


async def _machine_of(token: str | None) -> AgentMachine | None:
    if token is None:
        return None
    async with lab_sessions()() as session:
        return await authenticate(session, token)


def require_agent[**P, R](view: View[P, R]) -> View[P, R]:
    """Allow the view only to an agent with a valid machine token; others get 401."""

    @wraps(view)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        counter: AttemptCounter = current_app.extensions["session_store"]
        key = f"agent_auth_failures:{request.remote_addr or 'unknown'}"
        _ensure_not_blocked(counter, key)
        machine = await _machine_of(_bearer())
        if machine is None:
            counter.incr(key, ATTEMPT_WINDOW_SECONDS)
            # One message for a missing, wrong or rotated token: nothing to probe.
            raise NotAuthenticatedError("invalid_agent_token", "Invalid agent token.")
        if (request.content_length or 0) > MAX_BODY_BYTES:
            raise PayloadTooLargeError("request_too_large", "The request is too large.")
        request.max_content_length = MAX_BODY_BYTES  # also caps chunked bodies
        g.agent_machine = machine
        return await view(*args, **kwargs)

    return wrapper


def current_machine() -> AgentMachine:
    """The machine `require_agent` identified for this request."""
    machine = g.get("agent_machine")
    if not isinstance(machine, AgentMachine):
        raise RuntimeError("current_machine() needs @require_agent first")
    return machine
