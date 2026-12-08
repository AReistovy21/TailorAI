"""Access control: a view guarded here needs a signed-in user."""

from collections.abc import Awaitable, Callable
from functools import wraps

from flask import current_app, g, request

from app.core.errors import NotAuthenticatedError
from app.core.sessions import SESSION_COOKIE, SessionData, SessionStore, load_session

GUARD_ATTRIBUTE: str = "login_guarded"

type View[**P, R] = Callable[P, Awaitable[R]]


def require_login[**P, R](view: View[P, R]) -> View[P, R]:
    """Allow the view only to a signed-in user; others get 401."""

    @wraps(view)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        store: SessionStore = current_app.extensions["session_store"]
        session = load_session(store, request.cookies.get(SESSION_COOKIE))
        if session is None:
            raise NotAuthenticatedError("not_authenticated", "Sign in first")
        g.session = session
        return await view(*args, **kwargs)

    setattr(wrapper, GUARD_ATTRIBUTE, True)
    return wrapper


def current_user() -> SessionData:
    """The session `require_login` loaded for this request."""
    session = g.get("session")
    if not isinstance(session, SessionData):
        raise RuntimeError("current_user() needs @require_login first")
    return session
