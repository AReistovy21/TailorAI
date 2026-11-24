"""Login can ask for a longer session (P1c.10b)."""

import uuid

from flask import Flask
from flask.testing import FlaskClient

from app.core.sessions import (
    REMEMBER_TTL_SECONDS,
    SESSION_COOKIE,
    SESSION_TTL_SECONDS,
    create_session,
    session_key,
    user_sessions_key,
)
from conftest import FakeSessionStore, create_user

PASSWORD = "Strong-password-1!"


def _login(client: FlaskClient, **extra: object) -> int:
    token = client.get("/api/auth/csrf").get_json()["csrfToken"]
    return client.post(
        "/api/auth/login",
        json={"email": "k@fit.io", "password": PASSWORD, **extra},
        headers={"X-CSRF-Token": token},
    ).status_code


def _ttls(client: FlaskClient, store: FakeSessionStore) -> tuple[int, int]:
    cookie = client.get_cookie(SESSION_COOKIE)
    assert cookie is not None
    return cookie.max_age or 0, store.ttls[session_key(cookie.value)]


def test_login_given_remember_me_keeps_the_session_for_30_days(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    create_user(app, "k@fit.io", PASSWORD)

    assert _login(client, rememberMe=True) == 200

    assert _ttls(client, session_store) == (REMEMBER_TTL_SECONDS, REMEMBER_TTL_SECONDS)


def test_login_without_remember_me_keeps_the_short_session(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    create_user(app, "k@fit.io", PASSWORD)

    assert _login(client) == 200

    assert _ttls(client, session_store) == (SESSION_TTL_SECONDS, SESSION_TTL_SECONDS)


def test_login_given_non_boolean_remember_me_returns_422(
    app: Flask, client: FlaskClient
) -> None:
    create_user(app, "k@fit.io", PASSWORD)

    assert _login(client, rememberMe="yes please") == 422


def test_a_short_session_never_shortens_the_index_of_a_long_one(
    session_store: FakeSessionStore,
) -> None:
    user_id = uuid.uuid4()

    create_session(session_store, user_id, remember=True)
    create_session(session_store, user_id, remember=False)

    assert session_store.ttls[user_sessions_key(user_id)] == REMEMBER_TTL_SECONDS
