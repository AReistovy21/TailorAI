"""API tests for Tailor-Fit open sign-up, login, logout and /me."""

from flask.testing import FlaskClient

from app.fit.auth.csrf import FIT_SESSION_COOKIE

CSRF_URL = "/api/fit/auth/csrf"
SIGNUP_URL = "/api/fit/auth/signup"
LOGIN_URL = "/api/fit/auth/login"
LOGOUT_URL = "/api/fit/auth/logout"
ME_URL = "/api/fit/auth/me"


def _csrf(client: FlaskClient) -> str:
    token: str = client.get(CSRF_URL).get_json()["csrfToken"]
    return token


def test_signup_given_valid_payload_creates_user_and_sets_session(
    client: FlaskClient,
) -> None:
    response = client.post(
        SIGNUP_URL,
        json={"email": "Trader@Fit.io", "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(client)},
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["email"] == "trader@fit.io"
    assert client.get_cookie(FIT_SESSION_COOKIE) is not None
    assert client.get(ME_URL).status_code == 200


def test_signup_given_duplicate_email_returns_409(client: FlaskClient) -> None:
    csrf = _csrf(client)
    assert (
        client.post(
            SIGNUP_URL,
            json={"email": "dup@fit.io", "password": "strong-password-1"},
            headers={"X-CSRF-Token": csrf},
        ).status_code
        == 201
    )

    dup = client.post(
        SIGNUP_URL,
        json={"email": "DUP@fit.io", "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert dup.status_code == 409
    assert dup.get_json()["detail"]["code"] == "email_taken"


def test_login_logout_and_me_flow(client: FlaskClient) -> None:
    client.post(
        SIGNUP_URL,
        json={"email": "user@fit.io", "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    client.post(LOGOUT_URL, headers={"X-CSRF-Token": _csrf(client)})
    assert client.get(ME_URL).status_code == 401

    login_res = client.post(
        LOGIN_URL,
        json={"email": "user@fit.io", "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert login_res.status_code == 200
    assert client.get(ME_URL).get_json()["email"] == "user@fit.io"


def test_login_given_5_failures_returns_429(client: FlaskClient) -> None:
    client.post(
        SIGNUP_URL,
        json={"email": "rate@fit.io", "password": "strong-password-1"},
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
        json={"email": "rate@fit.io", "password": "strong-password-1"},
        headers={"X-CSRF-Token": _csrf(client)},
    )
    assert blocked.status_code == 429
    assert blocked.get_json()["detail"]["code"] == "too_many_attempts"
    assert int(blocked.headers["Retry-After"]) > 0
