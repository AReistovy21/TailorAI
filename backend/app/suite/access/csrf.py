"""Central CSRF protection of the Suite API: issue tokens and verify mutations."""

import hmac
import secrets

from flask import Response, current_app, request

from app.core.errors import PermissionDeniedError
from app.core.sessions import SESSION_COOKIE, SessionStore, load_session
from app.suite.access.decorators import GUARD_ATTRIBUTE

CSRF_HEADER = "X-CSRF-Token"
CSRF_COOKIE = "suite_csrf"
ANONYMOUS_TTL_SECONDS = 2 * 60 * 60
SUITE_PREFIX = "/api/suite/"
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def anonymous_key(anonymous_id: str) -> str:
    """Redis key of the CSRF token of a pre-login (anonymous) client."""
    return f"suite:csrf:{anonymous_id}"


def _store() -> SessionStore:
    store: SessionStore = current_app.extensions["suite_session_store"]
    return store


def _anonymous_token(store: SessionStore) -> str | None:
    anonymous_id = request.cookies.get(CSRF_COOKIE)
    return store.get(anonymous_key(anonymous_id)) if anonymous_id else None


def issue_token() -> tuple[str, str | None]:
    """Return the caller's CSRF token, and a new anonymous id when one was created.

    Bound to the session when there is one, otherwise to an anonymous id kept in
    the `suite_csrf` cookie, with the token itself only server-side.
    """
    store = _store()
    session = load_session(store, request.cookies.get(SESSION_COOKIE))
    if session is not None:
        return session.csrf_token, None
    existing = _anonymous_token(store)
    if existing is not None:
        return existing, None
    anonymous_id, token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    store.set(anonymous_key(anonymous_id), token, ANONYMOUS_TTL_SECONDS)
    return token, anonymous_id


def set_anonymous_cookie(response: Response, anonymous_id: str) -> None:
    """Send the anonymous id the CSRF token is bound to."""
    response.set_cookie(
        CSRF_COOKIE,
        anonymous_id,
        max_age=ANONYMOUS_TTL_SECONDS,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )


def verify_csrf() -> None:
    """Reject a mutating Suite request whose X-CSRF-Token is missing or wrong.

    Runs as `before_request`, so before any permission or group check and any
    route body. A guarded route without a session is left to its guard (401).
    Stateless API-key requests are exempt from CSRF checks.
    """
    if request.method not in MUTATING_METHODS or not request.path.startswith(
        SUITE_PREFIX
    ):
        return
    if _has_api_key_header():
        return
    store = _store()
    session = load_session(store, request.cookies.get(SESSION_COOKIE))
    if session is None and _is_guarded_endpoint():
        return
    expected = session.csrf_token if session else _anonymous_token(store)
    sent = request.headers.get(CSRF_HEADER, "")
    if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
        raise PermissionDeniedError("csrf_invalid", "Missing or invalid CSRF token")


def _has_api_key_header() -> bool:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer tai_"):
        return True
    return request.headers.get("X-API-Key", "").startswith("tai_")


def _is_guarded_endpoint() -> bool:
    view = current_app.view_functions.get(request.endpoint or "")
    return getattr(view, GUARD_ATTRIBUTE, False) is True
