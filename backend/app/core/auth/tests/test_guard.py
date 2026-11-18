import uuid

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.auth.guard import GUARD_ATTRIBUTE, current_user, require_login
from app.core.sessions import SESSION_COOKIE, create_session
from conftest import FakeSessionStore


@require_login
async def _whoami() -> dict[str, str]:
    return {"userId": str(current_user().user_id)}


@pytest.fixture
def guarded_client(app: Flask, client: FlaskClient) -> FlaskClient:
    app.add_url_rule("/api/lab/_whoami", "whoami", _whoami)
    return client


def test_require_login_given_no_session_returns_401(
    guarded_client: FlaskClient,
) -> None:
    response = guarded_client.get("/api/lab/_whoami")

    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_require_login_given_unknown_session_cookie_returns_401(
    guarded_client: FlaskClient,
) -> None:
    guarded_client.set_cookie(SESSION_COOKIE, "not-a-session")

    assert guarded_client.get("/api/lab/_whoami").status_code == 401


def test_require_login_given_session_runs_the_view_with_that_user(
    guarded_client: FlaskClient, session_store: FakeSessionStore
) -> None:
    user_id = uuid.uuid4()
    guarded_client.set_cookie(
        SESSION_COOKIE, create_session(session_store, user_id)
    )

    response = guarded_client.get("/api/lab/_whoami")

    assert response.status_code == 200
    assert response.get_json() == {"userId": str(user_id)}


def test_require_login_given_a_view_marks_it_as_guarded() -> None:
    assert getattr(_whoami, GUARD_ATTRIBUTE, False) is True


def test_current_user_given_no_guard_raises(app: Flask) -> None:
    with app.test_request_context("/"), pytest.raises(RuntimeError):
        current_user()
