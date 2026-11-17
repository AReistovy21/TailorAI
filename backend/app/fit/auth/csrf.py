"""Central CSRF protection and session helpers for Tailor-Fit."""

import hmac
import secrets
import uuid

from flask import Response, current_app, request
from pydantic import ValidationError

from app.core.errors import PermissionDeniedError
from app.core.sessions import SESSION_TTL_SECONDS, SessionData, SessionStore

FIT_SESSION_COOKIE = "fit_session"
FIT_CSRF_COOKIE = "fit_csrf"
ANONYMOUS_TTL_SECONDS = 2 * 60 * 60
# Lab routes are used after the Fit login, so they share its session and CSRF token.
FIT_PREFIXES: tuple[str, ...] = ("/api/fit/", "/api/lab/")
CSRF_HEADER = "X-CSRF-Token"
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
GUARDED_FIT_ENDPOINTS = frozenset({"fit_auth.logout"})


def fit_session_key(session_id: str) -> str:
    return f"fit:session:{session_id}"


def fit_anonymous_key(anonymous_id: str) -> str:
    return f"fit:csrf:{anonymous_id}"


def _store() -> SessionStore:
    store: SessionStore = current_app.extensions["suite_session_store"]
    return store


def create_fit_session(store: SessionStore, user_id: uuid.UUID) -> str:
    session_id = secrets.token_urlsafe(32)
    data = SessionData(user_id=user_id, csrf_token=secrets.token_urlsafe(32))
    store.set(
        fit_session_key(session_id),
        data.model_dump_json(by_alias=True),
        SESSION_TTL_SECONDS,
    )
    return session_id


def load_fit_session(store: SessionStore, session_id: str | None) -> SessionData | None:
    if not session_id:
        return None
    raw = store.get(fit_session_key(session_id))
    if raw is None:
        return None
    try:
        return SessionData.model_validate_json(raw)
    except ValidationError:
        return None


def delete_fit_session(store: SessionStore, session_id: str) -> None:
    store.delete(fit_session_key(session_id))


def _anonymous_token(store: SessionStore) -> str | None:
    anonymous_id = request.cookies.get(FIT_CSRF_COOKIE)
    return store.get(fit_anonymous_key(anonymous_id)) if anonymous_id else None


def issue_fit_token() -> tuple[str, str | None]:
    store = _store()
    session = load_fit_session(store, request.cookies.get(FIT_SESSION_COOKIE))
    if session is not None:
        return session.csrf_token, None
    existing = _anonymous_token(store)
    if existing is not None:
        return existing, None
    anonymous_id, token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    store.set(fit_anonymous_key(anonymous_id), token, ANONYMOUS_TTL_SECONDS)
    return token, anonymous_id


def set_fit_anonymous_cookie(response: Response, anonymous_id: str) -> None:
    response.set_cookie(
        FIT_CSRF_COOKIE,
        anonymous_id,
        max_age=ANONYMOUS_TTL_SECONDS,
        httponly=True,
        secure=request.is_secure,
        samesite="Lax",
    )


def verify_fit_csrf() -> None:
    if request.method not in MUTATING_METHODS or not request.path.startswith(
        FIT_PREFIXES
    ):
        return
    store = _store()
    session = load_fit_session(store, request.cookies.get(FIT_SESSION_COOKIE))
    if session is None and request.endpoint in GUARDED_FIT_ENDPOINTS:
        return
    expected = session.csrf_token if session else _anonymous_token(store)
    sent = request.headers.get(CSRF_HEADER, "")
    if not expected or not hmac.compare_digest(sent.encode(), expected.encode()):
        raise PermissionDeniedError("csrf_invalid", "Missing or invalid CSRF token")
