"""API tests for open sign-up, login, logout and /me."""

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.sessions import SESSION_COOKIE
from conftest import run, sessionmaker_of

CSRF_URL = "/api/auth/csrf"
SIGNUP_URL = "/api/auth/signup"
LOGIN_URL = "/api/auth/login"
LOGOUT_URL = "/api/auth/logout"
ME_URL = "/api/auth/me"


def _csrf(client: FlaskClient) -> str:
    token: str = client.get(CSRF_URL).get_json()["csrfToken"]
    return token


def test_signup_given_valid_payload_creates_user_and_sets_session(
    client: FlaskClient,
) -> None:
    response = client.post(
        SIGNUP_URL,
        json={"email": "Trader@Fit.io", "password": "Strong-password-1!"},
        headers={"X-CSRF-Token": _csrf(client)},
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["email"] == "trader@fit.io"
    assert client.get_cookie(SESSION_COOKIE) is not None
    assert client.get(ME_URL).status_code == 200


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


def test_login_given_legacy_weak_password_is_not_policed(client: FlaskClient) -> None:
    """The policy applies to new passwords only: login just checks the hash."""
    response = client.post(
        LOGIN_URL,
        json={"email": "old@fit.io", "password": "weak"},
        headers={"X-CSRF-Token": _csrf(client)},
    )

    assert response.status_code == 401


def test_signup_given_duplicate_email_returns_409(client: FlaskClient) -> None:
    csrf = _csrf(client)
    assert (
        client.post(
            SIGNUP_URL,
            json={"email": "dup@fit.io", "password": "Strong-password-1!"},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 201
    )

    dup = client.post(
        SIGNUP_URL,
        json={"email": "DUP@fit.io", "password": "Strong-password-1!"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert dup.status_code == 409
    assert dup.get_json()["detail"]["code"] == "email_taken"


def test_login_logout_and_me_flow(client: FlaskClient) -> None:
    client.post(
        SIGNUP_URL,
        json={"email": "user@fit.io", "password": "Strong-password-1!"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    client.post(LOGOUT_URL, headers={"X-CSRF-Token": _csrf(client)})
    assert client.get(ME_URL).status_code == 401

    login_res = client.post(
        LOGIN_URL,
        json={"email": "user@fit.io", "password": "Strong-password-1!"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert login_res.status_code == 200
    assert client.get(ME_URL).get_json()["email"] == "user@fit.io"


def test_login_given_5_failures_returns_429(client: FlaskClient) -> None:
    client.post(
        SIGNUP_URL,
        json={"email": "rate@fit.io", "password": "Strong-password-1!"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    client.post(LOGOUT_URL, headers={"X-CSRF-Token": _csrf(client)})

    for _ in range(5):
        res = client.post(
            LOGIN_URL,
            json={"email": "rate@fit.io", "password": "wrong-password"},
            headers={"X-CSRF-Token": _csrf(client)},
        )
        assert res.status_code == 401

    blocked = client.post(
        LOGIN_URL,
        json={"email": "rate@fit.io", "password": "Strong-password-1!"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert blocked.status_code == 429
    assert blocked.get_json()["detail"]["code"] == "too_many_attempts"
    assert int(blocked.headers["Retry-After"]) > 0


def test_me_given_session_of_deleted_user_returns_401(
    app: Flask, client: FlaskClient
) -> None:
    client.post(
        SIGNUP_URL,
        json={"email": "gone@fit.io", "password": "Strong-password-1!"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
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
