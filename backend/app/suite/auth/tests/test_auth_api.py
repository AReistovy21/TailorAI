"""Suite login, logout and current user (TAILOR-46)."""

import uuid

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from app.core.sessions import SESSION_COOKIE, session_key
from conftest import FakeSessionStore, create_user

EMAIL = "admin@quantlab.io"
PASSWORD = "Password123!"
LOGIN_URL = "/api/suite/auth/login"
ME_URL = "/api/suite/auth/me"
LOGOUT_URL = "/api/suite/auth/logout"


def _csrf(client: FlaskClient) -> str:
    token = client.get("/api/suite/auth/csrf").get_json()["csrfToken"]
    assert isinstance(token, str)
    return token


def _login(
    client: FlaskClient, email: str = EMAIL, password: str = PASSWORD
) -> TestResponse:
    return client.post(
        LOGIN_URL,
        json={"email": email, "password": password},
        headers={"X-CSRF-Token": _csrf(client)},
    )


def _session_cookie(response: TestResponse) -> str:
    cookies = [
        c
        for c in response.headers.getlist("Set-Cookie")
        if c.startswith(f"{SESSION_COOKIE}=")
    ]
    assert len(cookies) == 1
    return cookies[0]


@pytest.fixture
def admin_id(app: Flask) -> uuid.UUID:
    return create_user(app, EMAIL, PASSWORD)


# --- login -------------------------------------------------------------------


def test_login_given_valid_credentials_returns_user_and_session_cookie(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    response = _login(client)

    assert response.status_code == 200
    body = response.get_json()
    assert body["id"] == str(admin_id)
    assert body["email"] == EMAIL
    assert body["role"] == "admin"
    assert body["isActive"] is True
    assert "users:manage" in body["permissions"]
    assert body["groups"] == []
    assert {"createdAt", "updatedAt"} <= body.keys()
    assert "passwordHash" not in body
    cookie = _session_cookie(response)
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie
    assert "Secure" not in cookie  # plain-http test client; Secure on https


def test_login_then_me_given_same_client_returns_admin(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    _login(client)

    response = client.get(ME_URL)

    assert response.status_code == 200
    assert response.get_json()["id"] == str(admin_id)
    assert response.get_json()["role"] == "admin"


def test_login_given_https_sets_secure_cookie(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    token = client.get("/api/suite/auth/csrf", base_url="https://localhost").get_json()[
        "csrfToken"
    ]
    response = client.post(
        LOGIN_URL,
        json={"email": EMAIL, "password": PASSWORD},
        headers={"X-CSRF-Token": token},
        base_url="https://localhost",
    )
    assert response.status_code == 200
    assert "Secure" in _session_cookie(response)


def test_login_given_mixed_case_email_logs_in(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    assert _login(client, email="Admin@QuantLab.io").status_code == 200


def test_login_given_new_session_rotates_csrf_token(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    before = _csrf(client)
    _login(client)
    assert _csrf(client) != before


@pytest.mark.parametrize(
    ("email", "password", "is_active"),
    [
        (EMAIL, "wrong-password", True),
        ("nobody@quantlab.io", PASSWORD, True),
        (EMAIL, PASSWORD, False),
    ],
    ids=["wrong_password", "unknown_email", "inactive_account"],
)
def test_login_given_bad_credentials_returns_same_401(
    app: Flask, client: FlaskClient, email: str, password: str, is_active: bool
) -> None:
    create_user(app, EMAIL, PASSWORD, is_active=is_active)

    response = _login(client, email, password)

    assert response.status_code == 401
    assert response.get_json() == {
        "detail": {
            "code": "invalid_credentials",
            "message": "Invalid email or password",
        }
    }
    assert SESSION_COOKIE not in {
        c.split("=")[0] for c in response.headers.getlist("Set-Cookie")
    }


def test_login_given_no_csrf_token_returns_403(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    response = client.post(LOGIN_URL, json={"email": EMAIL, "password": PASSWORD})
    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "csrf_invalid"


@pytest.mark.parametrize(
    "body",
    [
        {"email": EMAIL},
        {"email": "not-an-email", "password": PASSWORD},
        {"email": EMAIL, "password": ""},
        {"email": EMAIL, "password": "x" * 129},
        {"email": EMAIL, "password": PASSWORD, "extra": 1},
        None,
    ],
)
def test_login_given_invalid_body_returns_422(
    client: FlaskClient, body: object
) -> None:
    response = client.post(
        LOGIN_URL, json=body, headers={"X-CSRF-Token": _csrf(client)}
    )
    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"][0] == "body"


# --- rate limit --------------------------------------------------------------


def test_login_given_5_failures_for_email_returns_429_even_with_right_password(
    client: FlaskClient, admin_id: uuid.UUID, session_store: FakeSessionStore
) -> None:
    for _ in range(5):
        assert _login(client, password="wrong").status_code == 401

    response = _login(client)

    assert response.status_code == 429
    assert response.get_json()["detail"]["code"] == "too_many_attempts"
    assert int(response.headers["Retry-After"]) == 15 * 60


def test_login_given_5_failures_from_same_ip_blocks_other_emails(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    for index in range(5):
        assert _login(client, email=f"u{index}@quantlab.io").status_code == 401

    assert _login(client).status_code == 429


def test_login_given_4_failures_still_logs_in(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    for _ in range(4):
        _login(client, password="wrong")
    assert _login(client).status_code == 200


def test_login_given_failures_from_other_ip_and_email_not_blocked(
    app: Flask, admin_id: uuid.UUID
) -> None:
    attacker = app.test_client()
    for _ in range(5):
        attacker.post(
            LOGIN_URL,
            json={"email": "other@quantlab.io", "password": "wrong"},
            headers={"X-CSRF-Token": _csrf(attacker)},
            environ_base={"REMOTE_ADDR": "10.0.0.9"},
        )
    assert _login(app.test_client()).status_code == 200


# --- me / logout -------------------------------------------------------------


def test_me_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.get(ME_URL)
    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_logout_given_session_deletes_it_and_clears_cookie(
    client: FlaskClient, admin_id: uuid.UUID, session_store: FakeSessionStore
) -> None:
    _login(client)
    session_id = client.get_cookie(SESSION_COOKIE)
    assert session_id is not None

    response = client.post(LOGOUT_URL, headers={"X-CSRF-Token": _csrf(client)})

    assert response.status_code == 204
    assert session_key(session_id.value) not in session_store.values
    assert client.get_cookie(SESSION_COOKIE) is None
    assert client.get(ME_URL).status_code == 401


def test_logout_given_no_session_returns_401(client: FlaskClient) -> None:
    response = client.post(LOGOUT_URL)
    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_logout_given_no_csrf_token_returns_403_and_keeps_session(
    client: FlaskClient, admin_id: uuid.UUID
) -> None:
    _login(client)
    assert client.post(LOGOUT_URL).status_code == 403
    assert client.get(ME_URL).status_code == 200
