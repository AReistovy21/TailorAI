import uuid

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.fit.auth.csrf import FIT_SESSION_COOKIE, create_fit_session
from app.fit.auth.guard import require_fit_login
from conftest import FakeSessionStore


@require_fit_login
async def _change() -> dict[str, bool]:
    return {"ok": True}


@pytest.fixture
def lab_client(app: Flask, client: FlaskClient) -> FlaskClient:
    app.add_url_rule("/api/lab/_change", "lab_change", _change, methods=["POST"])
    return client


def _sign_in(client: FlaskClient, store: FakeSessionStore) -> str:
    session_id = create_fit_session(store, uuid.uuid4())
    client.set_cookie(FIT_SESSION_COOKIE, session_id)
    token: str = client.get("/api/fit/auth/csrf").get_json()["csrfToken"]
    return token


def test_post_lab_route_given_session_but_no_csrf_token_returns_403(
    lab_client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _sign_in(lab_client, session_store)

    response = lab_client.post("/api/lab/_change")

    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "csrf_invalid"


def test_post_lab_route_given_session_and_csrf_token_runs_the_view(
    lab_client: FlaskClient, session_store: FakeSessionStore
) -> None:
    token = _sign_in(lab_client, session_store)

    response = lab_client.post("/api/lab/_change", headers={"X-CSRF-Token": token})

    assert response.status_code == 200
