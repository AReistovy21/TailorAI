"""Forgot password: emailed code, single use, limits, no account leak (P1c.10a)."""

from flask import Flask
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from conftest import FakeMailer, create_user

OLD = "Strong-password-1!"
NEW = "Another-pass-2#"
EMAIL = "reset@fit.io"
FORGOT = "/api/auth/forgot-password"
RESET = "/api/auth/reset-password"


def _headers(client: FlaskClient) -> dict[str, str]:
    return {"X-CSRF-Token": client.get("/api/auth/csrf").get_json()["csrfToken"]}


def _forgot(client: FlaskClient, email: str = EMAIL) -> TestResponse:
    return client.post(FORGOT, json={"email": email}, headers=_headers(client))


def _reset(
    client: FlaskClient, code: str, password: str = NEW, email: str = EMAIL
) -> TestResponse:
    return client.post(
        RESET,
        json={"email": email, "code": code, "newPassword": password},
        headers=_headers(client),
    )


def _can_login(client: FlaskClient, password: str) -> bool:
    response = client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": password},
        headers=_headers(client),
    )
    return response.status_code == 200


def test_forgot_password_emails_a_code_that_resets_the_password(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)

    assert _forgot(client).status_code == 204
    assert _reset(client, mailer.last_code()).status_code == 204

    assert _can_login(client, NEW)
    assert not _can_login(client, OLD)


def test_code_works_only_once(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)
    _forgot(client)
    code = mailer.last_code()
    _reset(client, code)

    response = _reset(client, code, "Third-pass-3$")

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_code"


def test_wrong_code_returns_422_with_attempts_remaining(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)
    _forgot(client)
    wrong = "000000" if mailer.last_code() != "000000" else "111111"

    response = _reset(client, wrong)

    assert response.status_code == 422
    assert response.get_json()["detail"]["attemptsRemaining"] == 4
    assert _can_login(client, OLD)


def test_too_many_wrong_codes_return_429_even_for_the_right_code(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)
    _forgot(client)
    right = mailer.last_code()
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        _reset(client, wrong)

    assert _reset(client, right).status_code == 429


def test_unknown_email_gets_same_answers_as_a_known_one(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)

    forgot = _forgot(client, "nobody@fit.io")
    reset = _reset(client, "123456", email="nobody@fit.io")

    assert forgot.status_code == 204
    assert mailer.sent == []
    assert reset.status_code == 422
    assert reset.get_json()["detail"]["code"] == "invalid_code"
    assert reset.get_json()["detail"]["attemptsRemaining"] == 4


def test_forgot_password_is_rate_limited_without_telling_the_client(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)

    statuses = [_forgot(client).status_code for _ in range(5)]

    assert statuses == [204] * 5
    assert len(mailer.sent) == 3


def test_mail_outage_does_not_reveal_the_account(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)
    mailer.fail = True

    assert _forgot(client).status_code == 204


def test_weak_new_password_returns_422_and_keeps_the_code_valid(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)
    _forgot(client)
    code = mailer.last_code()

    assert _reset(client, code, "weak").status_code == 422
    assert _reset(client, code).status_code == 204


def test_reset_ends_the_sessions_of_the_account(
    app: Flask,
    client: FlaskClient,
    mailer: FakeMailer,
) -> None:
    create_user(app, EMAIL, OLD)
    assert _can_login(client, OLD)
    assert client.get("/api/auth/me").status_code == 200
    _forgot(client)

    _reset(client, mailer.last_code())

    assert client.get("/api/auth/me").status_code == 401


def test_signup_code_does_not_open_a_password_reset(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    client.post(
        "/api/auth/signup",
        json={"email": "pending@fit.io", "password": OLD},
        headers=_headers(client),
    )

    response = _reset(client, mailer.last_code(), email="pending@fit.io")

    assert response.status_code == 422


def test_forgot_and_reset_without_csrf_token_return_403(
    app: Flask, client: FlaskClient
) -> None:
    create_user(app, EMAIL, OLD)

    assert client.post(FORGOT, json={"email": EMAIL}).status_code == 403
    body = {"email": EMAIL, "code": "123456", "newPassword": NEW}
    assert client.post(RESET, json=body).status_code == 403


def test_reset_ends_a_remember_me_session_too(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, EMAIL, OLD)
    login = client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": OLD, "rememberMe": True},
        headers=_headers(client),
    )
    assert login.status_code == 200
    _forgot(client)

    _reset(client, mailer.last_code())

    assert client.get("/api/auth/me").status_code == 401
