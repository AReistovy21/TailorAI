"""Sign-up needs an emailed code before the account can sign in (P1b.2)."""

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text
from werkzeug.test import TestResponse

from app.core.sessions import SESSION_COOKIE
from conftest import FakeMailer, FakeSessionStore, create_user, run, sessionmaker_of

PASSWORD = "Strong-password-1!"
NEW_PASSWORD = "Another-pass-2#"
EMAIL = "new@fit.io"


def _headers(client: FlaskClient) -> dict[str, str]:
    token = client.get("/api/auth/csrf").get_json()["csrfToken"]
    return {"X-CSRF-Token": token}


def _signup(client: FlaskClient, password: str = PASSWORD) -> int:
    return client.post(
        "/api/auth/signup",
        json={"email": EMAIL, "password": password},
        headers=_headers(client),
    ).status_code


def _verify(client: FlaskClient, code: str) -> TestResponse:
    return client.post(
        "/api/auth/verify-email",
        json={"email": EMAIL, "code": code},
        headers=_headers(client),
    )


def _resend(client: FlaskClient, email: str = EMAIL) -> TestResponse:
    return client.post(
        "/api/auth/resend-code", json={"email": email}, headers=_headers(client)
    )


def _login(client: FlaskClient, password: str = PASSWORD) -> TestResponse:
    return client.post(
        "/api/auth/login",
        json={"email": EMAIL, "password": password},
        headers=_headers(client),
    )


def _wrong_code(right: str) -> str:
    return "000000" if right != "000000" else "111111"


def _verified_at(app: Flask) -> object:
    async def read() -> object:
        async with sessionmaker_of(app)() as session:
            return await session.scalar(
                text("SELECT email_verified_at FROM users WHERE email = :e"),
                {"e": EMAIL},
            )

    return run(read())


def test_signup_given_valid_payload_returns_202_sends_code_and_no_session(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    response = client.post(
        "/api/auth/signup",
        json={"email": "New@Fit.io", "password": PASSWORD},
        headers=_headers(client),
    )

    assert response.status_code == 202
    assert response.get_json() == {"email": EMAIL, "verificationRequired": True}
    assert client.get_cookie(SESSION_COOKIE) is None
    assert [mail.to for mail in mailer.sent] == [EMAIL]
    assert len(mailer.last_code()) == 6
    assert _verified_at(app) is None


def test_verify_given_correct_code_verifies_and_signs_in(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    _signup(client)

    response = _verify(client, mailer.last_code())

    assert response.status_code == 200
    assert response.get_json()["email"] == EMAIL
    assert client.get_cookie(SESSION_COOKIE) is not None
    assert client.get("/api/auth/me").status_code == 200
    assert _verified_at(app) is not None


def test_verify_given_wrong_code_returns_422_without_session(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    _signup(client)

    response = _verify(client, _wrong_code(mailer.last_code()))

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_code"
    assert client.get_cookie(SESSION_COOKIE) is None


def _remaining(response: TestResponse) -> object:
    return response.get_json()["detail"].get("attemptsRemaining")


def test_verify_given_wrong_codes_reports_attempts_remaining(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    _signup(client)
    wrong = _wrong_code(mailer.last_code())

    first = _verify(client, wrong)
    second = _verify(client, wrong)

    assert [_remaining(first), _remaining(second)] == [4, 3]


def test_verify_given_unknown_email_answers_like_a_wrong_code(
    client: FlaskClient,
) -> None:
    def guess() -> TestResponse:
        return client.post(
            "/api/auth/verify-email",
            json={"email": "nobody@fit.io", "code": "123456"},
            headers=_headers(client),
        )

    answers = [guess() for _ in range(5)]
    blocked = guess()

    assert [a.status_code for a in answers] == [422] * 5
    assert [a.get_json()["detail"]["code"] for a in answers] == ["invalid_code"] * 5
    assert [_remaining(a) for a in answers] == [4, 3, 2, 1, 0]
    assert blocked.status_code == 429
    assert blocked.get_json()["detail"]["code"] == "too_many_attempts"


def test_verify_given_verified_email_counts_attempts_like_any_other(
    app: Flask, client: FlaskClient
) -> None:
    create_user(app, EMAIL, PASSWORD)

    response = _verify(client, "123456")

    assert _remaining(response) == 4


def test_verify_given_expired_code_answers_like_a_wrong_one(
    client: FlaskClient, mailer: FakeMailer, session_store: FakeSessionStore
) -> None:
    """An expired code must not tell the caller that the account exists."""
    _signup(client)
    for key in [k for k in session_store.values if k.startswith("verify_code:")]:
        session_store.delete(key)

    response = _verify(client, mailer.last_code())

    assert response.get_json()["detail"] == {
        "code": "invalid_code",
        "message": "The code is wrong or has expired",
        "attemptsRemaining": 4,
    }


def test_verify_given_5_wrong_codes_blocks_even_the_right_one(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    _signup(client)
    right = mailer.last_code()

    for _ in range(5):
        assert _verify(client, _wrong_code(right)).status_code == 422
    blocked = _verify(client, right)

    assert blocked.status_code == 429
    assert blocked.get_json()["detail"]["code"] == "too_many_attempts"
    assert client.get_cookie(SESSION_COOKIE) is None


def test_verify_given_expired_code_returns_422(
    client: FlaskClient, mailer: FakeMailer, session_store: FakeSessionStore
) -> None:
    _signup(client)
    for key in [k for k in session_store.values if k.startswith("verify_code:")]:
        session_store.delete(key)

    response = _verify(client, mailer.last_code())

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_code"


def test_verify_given_already_verified_email_returns_422(
    app: Flask, client: FlaskClient
) -> None:
    create_user(app, EMAIL, PASSWORD)

    response = _verify(client, "123456")

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_code"


def test_login_given_unverified_account_returns_403_only_with_right_password(
    client: FlaskClient,
) -> None:
    _signup(client)

    right = _login(client)
    wrong = _login(client, "Wrong-pass-9!")

    assert right.status_code == 403
    assert right.get_json()["detail"]["code"] == "email_not_verified"
    assert wrong.status_code == 401
    assert client.get_cookie(SESSION_COOKIE) is None


def test_login_given_verified_account_signs_in(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    _signup(client)
    _verify(client, mailer.last_code())
    client.post("/api/auth/logout", headers=_headers(client))

    assert _login(client).status_code == 200


def test_signup_given_unverified_email_keeps_the_first_password_and_resends(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    """An attacker re-signing up a victim's pending email must not set the password."""
    _signup(client)  # the victim

    assert _signup(client, NEW_PASSWORD) == 202  # the attacker
    assert len(mailer.sent) == 2
    _verify(client, mailer.last_code())
    client.post("/api/auth/logout", headers=_headers(client))

    assert _login(client, NEW_PASSWORD).status_code == 401
    assert _login(client, PASSWORD).status_code == 200


def _fixed_codes(monkeypatch: pytest.MonkeyPatch, *codes: int) -> None:
    values = iter(codes)
    monkeypatch.setattr(
        "app.core.auth.verification.secrets.randbelow", lambda _limit: next(values)
    )


def test_resend_given_unverified_email_sends_new_code_and_invalidates_old(
    client: FlaskClient, mailer: FakeMailer, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fixed_codes(monkeypatch, 111111, 222222)
    _signup(client)

    assert _resend(client).status_code == 204

    assert [mail.body.count("222222") for mail in mailer.sent] == [0, 1]
    assert _verify(client, "111111").status_code == 422
    assert _verify(client, "222222").status_code == 200


def test_verify_given_wrong_guesses_before_a_resend_still_count_after_it(
    client: FlaskClient, mailer: FakeMailer, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fixed_codes(monkeypatch, 111111, 222222)
    _signup(client)
    for _ in range(3):
        _verify(client, "000000")
    _resend(client)
    for _ in range(2):
        _verify(client, "000000")

    response = _verify(client, "222222")

    assert response.status_code == 429
    assert client.get_cookie(SESSION_COOKIE) is None


def test_resend_given_unknown_or_verified_email_answers_204_and_sends_nothing(
    app: Flask, client: FlaskClient, mailer: FakeMailer
) -> None:
    create_user(app, "done@fit.io", PASSWORD)

    assert _resend(client, "nobody@fit.io").status_code == 204
    assert _resend(client, "done@fit.io").status_code == 204
    assert mailer.sent == []


def test_resend_given_3_mails_in_the_window_still_answers_204_but_sends_no_more(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    """Over the limit looks like an unknown email: no way to probe accounts."""
    _signup(client)  # first mail
    assert _resend(client).status_code == 204  # second
    assert _resend(client).status_code == 204  # third

    assert _resend(client).status_code == 204
    assert len(mailer.sent) == 3


def test_resend_given_mail_outage_still_answers_204(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    _signup(client)
    mailer.fail = True

    assert _resend(client).status_code == 204


def test_signup_given_4th_attempt_in_the_window_returns_429(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    for _ in range(3):
        assert _signup(client) == 202

    assert _signup(client) == 429
    assert len(mailer.sent) == 3


def test_signup_given_mail_outage_returns_503(
    client: FlaskClient, mailer: FakeMailer
) -> None:
    mailer.fail = True

    response = client.post(
        "/api/auth/signup",
        json={"email": EMAIL, "password": PASSWORD},
        headers=_headers(client),
    )

    assert response.status_code == 503
    assert response.get_json()["detail"]["code"] == "mail_unavailable"
