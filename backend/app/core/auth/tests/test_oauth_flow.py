"""Sign in with Google or GitHub: state, PKCE, linking rules (P1b.3)."""

import base64
import hashlib
from urllib.parse import parse_qs, urlsplit

from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text
from werkzeug.test import TestResponse

from app.core.auth.oauth_providers import OAuthProfile
from app.core.sessions import SESSION_COOKIE
from conftest import FakeOAuthProvider, create_user, run, sessionmaker_of

ORIGIN = "http://localhost:5173"
START = "/api/auth/oauth/google/start"
CALLBACK = "/api/auth/oauth/google/callback"
REDIRECT_URI = f"{ORIGIN}{CALLBACK}"
PASSWORD = "Strong-password-1!"


def _start(client: FlaskClient) -> str:
    """Begin the flow; return the state the provider would send back."""
    response = client.get(START)
    assert response.status_code == 302
    return parse_qs(urlsplit(response.headers["Location"]).query)["state"][0]


def _callback(client: FlaskClient, code: str, state: str) -> TestResponse:
    return client.get(CALLBACK, query_string={"code": code, "state": state})


def _error_of(response: TestResponse) -> str:
    location = urlsplit(response.headers["Location"])
    assert f"{location.scheme}://{location.netloc}{location.path}" == f"{ORIGIN}/login"
    return parse_qs(location.query)["error"][0]


def _count(app: Flask, sql: str) -> int:
    async def read() -> int:
        async with sessionmaker_of(app)() as session:
            return int(await session.scalar(text(sql)) or 0)

    return run(read())


def test_providers_given_configured_provider_lists_its_name(
    client: FlaskClient,
) -> None:
    response = client.get("/api/auth/providers")

    assert response.status_code == 200
    assert response.get_json() == {"providers": ["google"]}


def test_start_given_known_provider_redirects_with_state_pkce_and_cookie(
    client: FlaskClient,
) -> None:
    response = client.get(START)

    assert response.status_code == 302
    query = parse_qs(urlsplit(response.headers["Location"]).query)
    assert len(query["state"][0]) >= 32
    assert len(query["challenge"][0]) >= 43
    assert query["redirect"] == [REDIRECT_URI]
    assert client.get_cookie("oauth_state") is not None


def test_start_given_unknown_provider_returns_404(client: FlaskClient) -> None:
    assert client.get("/api/auth/oauth/myspace/start").status_code == 404
    assert client.get("/api/auth/oauth/github/start").status_code == 404


def test_callback_given_new_email_creates_verified_user_and_signs_in(
    app: Flask, client: FlaskClient, oauth_provider: FakeOAuthProvider
) -> None:
    state = _start(client)

    response = _callback(client, "ok", state)

    assert response.status_code == 302
    assert response.headers["Location"] == f"{ORIGIN}/"
    assert client.get_cookie(SESSION_COOKIE) is not None
    assert client.get("/api/auth/me").get_json()["email"] == "oauth@fit.io"
    assert (
        _count(app, "SELECT count(*) FROM users WHERE email_verified_at IS NOT NULL")
        == 1
    )
    assert _count(app, "SELECT count(*) FROM identities") == 1
    assert oauth_provider.calls[0][:2] == ("ok", REDIRECT_URI)


def test_callback_sends_the_verifier_whose_hash_is_the_challenge(
    client: FlaskClient, oauth_provider: FakeOAuthProvider
) -> None:
    response = client.get(START)
    query = parse_qs(urlsplit(response.headers["Location"]).query)

    _callback(client, "ok", query["state"][0])

    verifier = oauth_provider.calls[0][2]
    digest = hashlib.sha256(verifier.encode()).digest()
    expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    assert query["challenge"][0] == expected


def test_callback_given_state_not_matching_cookie_is_refused(
    client: FlaskClient, oauth_provider: FakeOAuthProvider
) -> None:
    _start(client)

    response = _callback(client, "ok", "someone-elses-state")

    assert _error_of(response) == "oauth_state_invalid"
    assert client.get_cookie(SESSION_COOKIE) is None
    assert oauth_provider.calls == []


def test_callback_given_no_state_cookie_is_refused(
    app: Flask, client: FlaskClient, oauth_provider: FakeOAuthProvider
) -> None:
    state = _start(client)
    client.delete_cookie("oauth_state")

    response = _callback(client, "ok", state)

    assert _error_of(response) == "oauth_state_invalid"
    assert oauth_provider.calls == []


def test_callback_given_replayed_state_is_refused(client: FlaskClient) -> None:
    state = _start(client)
    assert _callback(client, "ok", state).headers["Location"] == f"{ORIGIN}/"
    client.delete_cookie(SESSION_COOKIE)
    client.set_cookie(
        "oauth_state", state
    )  # the cookie is right: only the server refuses

    replay = _callback(client, "ok", state)

    assert _error_of(replay) == "oauth_state_invalid"
    assert client.get_cookie(SESSION_COOKIE) is None


def test_callback_given_provider_failure_redirects_with_error_and_no_session(
    client: FlaskClient,
) -> None:
    state = _start(client)

    response = _callback(client, "bad", state)

    assert _error_of(response) == "oauth_failed"
    assert client.get_cookie(SESSION_COOKIE) is None


def test_callback_given_failure_names_the_provider_in_the_redirect(
    client: FlaskClient,
) -> None:
    state = _start(client)

    response = _callback(client, "bad", state)

    query = parse_qs(urlsplit(response.headers["Location"]).query)
    assert query["provider"] == ["google"]


def test_callback_given_provider_error_param_redirects_with_error(
    client: FlaskClient,
) -> None:
    state = _start(client)

    response = client.get(
        CALLBACK, query_string={"error": "access_denied", "state": state}
    )

    assert _error_of(response) == "oauth_failed"


def test_callback_given_unverified_provider_email_creates_nothing(
    app: Flask, client: FlaskClient, oauth_provider: FakeOAuthProvider
) -> None:
    oauth_provider.profile = OAuthProfile("sub-2", "victim@fit.io", False)
    state = _start(client)

    response = _callback(client, "ok", state)

    assert _error_of(response) == "oauth_email_unverified"
    assert client.get_cookie(SESSION_COOKIE) is None
    assert _count(app, "SELECT count(*) FROM users") == 0


def test_callback_given_existing_verified_account_links_the_same_user(
    app: Flask, client: FlaskClient
) -> None:
    user_id = create_user(app, "oauth@fit.io", PASSWORD)

    _callback(client, "ok", _start(client))

    assert client.get("/api/auth/me").get_json()["id"] == str(user_id)
    assert _count(app, "SELECT count(*) FROM users") == 1
    assert _count(app, "SELECT count(*) FROM identities") == 1


def test_callback_given_unverified_signup_verifies_it_and_voids_its_password(
    client: FlaskClient,
) -> None:
    """A pre-registered email must not keep its password once the owner arrives."""
    token = client.get("/api/auth/csrf").get_json()["csrfToken"]
    client.post(
        "/api/auth/signup",
        json={"email": "oauth@fit.io", "password": PASSWORD},
        headers={"X-CSRF-Token": token},
    )

    _callback(client, "ok", _start(client))
    client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": client.get("/api/auth/csrf").get_json()["csrfToken"]},
    )
    token = client.get("/api/auth/csrf").get_json()["csrfToken"]
    old_password = client.post(
        "/api/auth/login",
        json={"email": "oauth@fit.io", "password": PASSWORD},
        headers={"X-CSRF-Token": token},
    )

    assert old_password.status_code == 401


def test_callback_given_known_identity_signs_in_even_if_email_changed(
    app: Flask, client: FlaskClient, oauth_provider: FakeOAuthProvider
) -> None:
    _callback(client, "ok", _start(client))
    first_id = client.get("/api/auth/me").get_json()["id"]
    client.delete_cookie(SESSION_COOKIE)
    oauth_provider.profile = OAuthProfile("sub-1", "renamed@fit.io", True)

    _callback(client, "ok", _start(client))

    assert client.get("/api/auth/me").get_json()["id"] == first_id
    assert _count(app, "SELECT count(*) FROM users") == 1


def test_login_given_oauth_only_account_rejects_every_password(
    client: FlaskClient,
) -> None:
    _callback(client, "ok", _start(client))
    client.delete_cookie(SESSION_COOKIE)
    token = client.get("/api/auth/csrf").get_json()["csrfToken"]

    response = client.post(
        "/api/auth/login",
        json={"email": "oauth@fit.io", "password": PASSWORD},
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 401
