"""Suite access control: session, then permission or group (CSRF is in csrf.py)."""

import re
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import wraps

from flask import current_app, g, request

from app.core.errors import NotAuthenticatedError, PermissionDeniedError
from app.core.sessions import SESSION_COOKIE, SessionStore, load_session
from app.db.suite import get_suite_session
from app.suite.api_keys.service import KEY_PREFIX, authenticate_api_key
from app.suite.users.service import get_active_user_with_access

GUARD_ATTRIBUTE = "suite_guarded"
PUBLIC_ATTRIBUTE = "suite_public"
_PERMISSION = re.compile(r"^[a-z][a-z0-9_]*:[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class Principal:
    """The signed-in Suite user and what they may do, read fresh from the DB."""

    user_id: uuid.UUID
    permissions: frozenset[str]
    groups: frozenset[str]


type View[**P, R] = Callable[P, Awaitable[R]]


def require_permission[**P, R](permission: str) -> Callable[[View[P, R]], View[P, R]]:
    """Allow the view only to users whose role holds `permission`."""
    if not _PERMISSION.match(permission):
        raise ValueError(
            f"Permission must look like resource:action, got {permission!r}"
        )
    return _guard(lambda principal: permission in principal.permissions)


def require_group[**P, R](group: str) -> Callable[[View[P, R]], View[P, R]]:
    """Allow the view only to members of `group`."""
    return _guard(lambda principal: group in principal.groups)


def require_login[**P, R](view: View[P, R]) -> View[P, R]:
    """Allow the view to any signed-in, active user."""
    decorator: Callable[[View[P, R]], View[P, R]] = _guard(lambda _: True)
    return decorator(view)


def _guard[**P, R](
    allows: Callable[[Principal], bool],
) -> Callable[[View[P, R]], View[P, R]]:
    def decorator(view: View[P, R]) -> View[P, R]:
        @wraps(view)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            if not allows(await _current_principal()):
                raise PermissionDeniedError(
                    "permission_denied", "You do not have access"
                )
            return await view(*args, **kwargs)

        setattr(wrapper, GUARD_ATTRIBUTE, True)
        return wrapper

    return decorator


def current_suite_user() -> Principal:
    """The principal a guard decorator loaded for this request."""
    principal = g.get("suite_principal")
    if not isinstance(principal, Principal):
        raise RuntimeError("current_suite_user() needs a require_* decorator first")
    return principal


def _extract_api_key() -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
        if token.startswith(KEY_PREFIX):
            return token
    api_key = request.headers.get("X-API-Key", "").strip()
    if api_key.startswith(KEY_PREFIX):
        return api_key
    return None


async def _current_principal() -> Principal:
    cached = g.get("suite_principal")
    if isinstance(cached, Principal):
        return cached
    raw_api_key = _extract_api_key()
    if raw_api_key is not None:
        async with get_suite_session() as session:
            user = await authenticate_api_key(session, raw_api_key)
        if user is None:
            raise NotAuthenticatedError(
                "not_authenticated", "Invalid or revoked API key"
            )
    else:
        store: SessionStore = current_app.extensions["suite_session_store"]
        data = load_session(store, request.cookies.get(SESSION_COOKIE))
        if data is None:
            raise NotAuthenticatedError("not_authenticated", "Sign in first")
        async with get_suite_session() as session:
            user = await get_active_user_with_access(session, data.user_id)
        if user is None:
            raise NotAuthenticatedError("not_authenticated", "Sign in first")
    principal = Principal(
        user_id=user.id,
        permissions=frozenset(p.name for p in user.role.permissions),
        groups=frozenset(group.name for group in user.groups),
    )
    g.suite_principal = principal
    return principal


def public[**P, R](view: View[P, R]) -> View[P, R]:
    """Mark a Suite view as reachable without a session (CSRF still applies)."""
    setattr(view, PUBLIC_ATTRIBUTE, True)
    return view
