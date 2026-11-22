"""API tests for sign-up validation, login, logout and /me."""

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.sessions import SESSION_COOKIE
from conftest import FakeSessionStore, create_user, run, sessionmaker_of, sign_in

CSRF_URL = "/api/auth/csrf"
SIGNUP_URL = "/api/auth/signup"
LOGIN_URL = "/api/auth/login"
LOGOUT_URL = "/api/auth/logout"
ME_URL = "/api/auth/me"
PASSWORD = "Strong-password-1!"


def _csrf(client: FlaskClient) -> str:
    token: str = client.get(CSRF_URL).get_json()["csrfToken"]
    return token


def _login(client: FlaskClient, email: str, password: str = PASSWORD) -> int:
    return client.post(
        LOGIN_URL,
        json={"email": email, "password": password},
        headers={"X-CSRF-Token": _csrf(client)},
    ).status_code


@pytest.mark.parametrize(
    "password",
    ["Sh0rt!", "alllowercase1!", "NoSpecialChar1", "A" * 129 + "!"],
    ids=["too_short", "no_uppercase", "no_special", "too_long"],
)
def test_signup_given_weak_password_returns_422_and_creates_nothing(
    client: FlaskClient, password: str
) -> None:
    response = client.post(
        SIGNUP_URL,
        json={"email": "weak@fit.io", "password": password},
        headers={"X-CSRF-Token": _csrf(client)},
    )

    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"][-1] == "password"
    assert client.get_cookie(SESSION_COOKIE) is None


def test_signup_given_verified_email_returns_409(
    app: Flask, client: FlaskClient
) -> None:
    create_user(app, "dup@fit.io", PASSWORD)

    response = client.post(
        SIGNUP_URL,
        json={"email": "DUP@fit.io", "password": PASSWORD},
        headers={"X-CSRF-Token": _csrf(client)},
    )

    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "email_taken"


def test_login_given_legacy_weak_password_is_not_policed(client: FlaskClient) -> None:
    """The policy applies to new passwords only: login just checks the hash."""
    assert _login(client, "old@fit.io", "weak") == 401


def test_login_logout_and_me_flow(app: Flask, client: FlaskClient) -> None:
    create_user(app, "user@fit.io", PASSWORD)

    assert _login(client, "user@fit.io") == 200
    assert client.get(ME_URL).get_json()["email"] == "user@fit.io"
    client.post(LOGOUT_URL, headers={"X-CSRF-Token": _csrf(client)})
    assert client.get(ME_URL).status_code == 401


def test_login_given_5_failures_returns_429(app: Flask, client: FlaskClient) -> None:
    create_user(app, "rate@fit.io", PASSWORD)

    for _ in range(5):
        assert _login(client, "rate@fit.io", "wrong-password") == 401

    blocked = client.post(
        LOGIN_URL,
        json={"email": "rate@fit.io", "password": PASSWORD},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert blocked.status_code == 429
    assert blocked.get_json()["detail"]["code"] == "too_many_attempts"
    assert int(blocked.headers["Retry-After"]) > 0


def test_me_given_session_of_deleted_user_returns_401(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    user_id = create_user(app, "gone@fit.io", PASSWORD)
    sign_in(client, session_store, user_id)
    run(_truncate(app))

    assert client.get(ME_URL).status_code == 401


@pytest.mark.parametrize(
    "path", ["/api/suite/auth/login", "/api/fit/auth/login", "/api/fit/auth/me"]
)
def test_old_auth_paths_given_suite_or_fit_return_404(
    client: FlaskClient, path: str
) -> None:
    assert client.get(path).status_code == 404


async def _truncate(app: Flask) -> None:
    async with sessionmaker_of(app)() as session:
        await session.execute(text("TRUNCATE users CASCADE"))
        await session.commit()
