"""Fit access control: a view guarded here needs a signed-in Fit user."""

from collections.abc import Awaitable, Callable
from functools import wraps

from flask import current_app, g, request

from app.core.errors import NotAuthenticatedError
from app.core.sessions import SessionData, SessionStore
from app.fit.auth.csrf import FIT_SESSION_COOKIE, load_fit_session

FIT_GUARD_ATTRIBUTE: str = "fit_guarded"

type View[**P, R] = Callable[P, Awaitable[R]]


def require_fit_login[**P, R](view: View[P, R]) -> View[P, R]:
    """Allow the view only to a signed-in Fit user; others get 401."""

    @wraps(view)
    async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        store: SessionStore = current_app.extensions["suite_session_store"]
        session = load_fit_session(store, request.cookies.get(FIT_SESSION_COOKIE))
        if session is None:
            raise NotAuthenticatedError("not_authenticated", "Sign in first")
        g.fit_session = session
        return await view(*args, **kwargs)

    setattr(wrapper, FIT_GUARD_ATTRIBUTE, True)
    return wrapper


def current_fit_user() -> SessionData:
    """The session `require_fit_login` loaded for this request."""
    session = g.get("fit_session")
    if not isinstance(session, SessionData):
        raise RuntimeError("current_fit_user() needs @require_fit_login first")
    return session
