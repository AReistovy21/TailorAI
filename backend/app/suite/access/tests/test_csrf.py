"""Central CSRF protection of the Suite API (TAILOR-49)."""

import pytest
from flask import Blueprint, Flask
from flask.testing import FlaskClient

from app.suite.access.decorators import public, require_permission
from conftest import FakeSessionStore, LoginFactory

MUTATING = ["POST", "PUT", "PATCH", "DELETE"]
CSRF_URL = "/api/suite/auth/csrf"


@pytest.fixture
def probe_client(app: Flask, client: FlaskClient) -> FlaskClient:
    """A client of probe routes: one public (like login), one guarded."""
    blueprint = Blueprint("csrf_probe", __name__, url_prefix="/api/suite/csrf-probe")

    @blueprint.route("/public", methods=MUTATING)
    @public
    async def public_probe() -> dict[str, bool]:
        return {"ok": True}

    @blueprint.route("/guarded", methods=MUTATING)
    @require_permission("roles:manage")
    async def guarded_probe() -> dict[str, bool]:
        return {"ok": True}

    app.register_blueprint(blueprint)
    return client


def _token(client: FlaskClient) -> str:
    response = client.get(CSRF_URL)
    assert response.status_code == 200
    token = response.get_json()["csrfToken"]
    assert isinstance(token, str)
    return token


def _assert_csrf_invalid(response_json: object, status: int) -> None:
    assert status == 403
    assert isinstance(response_json, dict)
    assert response_json["detail"]["code"] == "csrf_invalid"


# --- issuing the token ---------------------------------------------------------


def test_csrf_endpoint_given_no_session_returns_token_kept_server_side(
    client: FlaskClient, session_store: FakeSessionStore
) -> None:
    response = client.get(CSRF_URL)
    assert response.status_code == 200
    token = response.get_json()["csrfToken"]
    assert len(token) >= 32
    assert token in session_store.values.values()
    assert response.headers["Cache-Control"] == "no-store"


def test_csrf_endpoint_given_same_anonymous_client_returns_same_token(
    client: FlaskClient,
) -> None:
    assert _token(client) == _token(client)


def test_csrf_endpoint_given_two_anonymous_clients_returns_different_tokens(
    app: Flask,
) -> None:
    assert _token(app.test_client()) != _token(app.test_client())


def test_csrf_endpoint_given_session_returns_session_token(
    client: FlaskClient, login: LoginFactory
) -> None:
    user = login(["roles:manage"])
    assert _token(client) == user.csrf


# --- public mutating route, anonymous token ---------------------------------------


@pytest.mark.parametrize("method", MUTATING)
def test_public_mutation_given_no_token_returns_403(
    probe_client: FlaskClient, method: str
) -> None:
    _token(probe_client)
    response = probe_client.open("/api/suite/csrf-probe/public", method=method)
    _assert_csrf_invalid(response.get_json(), response.status_code)


@pytest.mark.parametrize("method", MUTATING)
def test_public_mutation_given_wrong_token_returns_403(
    probe_client: FlaskClient, method: str
) -> None:
    _token(probe_client)
    response = probe_client.open(
        "/api/suite/csrf-probe/public",
        method=method,
        headers={"X-CSRF-Token": "wrong"},
    )
    _assert_csrf_invalid(response.get_json(), response.status_code)


@pytest.mark.parametrize("method", MUTATING)
def test_public_mutation_given_valid_anonymous_token_returns_200(
    probe_client: FlaskClient, method: str
) -> None:
    token = _token(probe_client)
    response = probe_client.open(
        "/api/suite/csrf-probe/public",
        method=method,
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200


def test_public_mutation_given_token_of_another_client_returns_403(
    app: Flask, probe_client: FlaskClient
) -> None:
    stolen = _token(app.test_client())
    _token(probe_client)
    response = probe_client.post(
        "/api/suite/csrf-probe/public", headers={"X-CSRF-Token": stolen}
    )
    _assert_csrf_invalid(response.get_json(), response.status_code)


def test_public_mutation_given_expired_anonymous_token_returns_403(
    probe_client: FlaskClient, session_store: FakeSessionStore
) -> None:
    token = _token(probe_client)
    session_store.values.clear()
    response = probe_client.post(
        "/api/suite/csrf-probe/public", headers={"X-CSRF-Token": token}
    )
    _assert_csrf_invalid(response.get_json(), response.status_code)


def test_public_mutation_given_header_but_no_csrf_cookie_returns_403(
    probe_client: FlaskClient,
) -> None:
    response = probe_client.post(
        "/api/suite/csrf-probe/public", headers={"X-CSRF-Token": "anything"}
    )
    _assert_csrf_invalid(response.get_json(), response.status_code)


# --- guarded mutating route, session token ----------------------------------------


@pytest.mark.parametrize("method", MUTATING)
def test_guarded_mutation_given_no_token_returns_403(
    probe_client: FlaskClient, login: LoginFactory, method: str
) -> None:
    _sign_in_probe(probe_client, login)
    response = probe_client.open("/api/suite/csrf-probe/guarded", method=method)
    _assert_csrf_invalid(response.get_json(), response.status_code)


@pytest.mark.parametrize("method", MUTATING)
def test_guarded_mutation_given_wrong_token_returns_403(
    probe_client: FlaskClient, login: LoginFactory, method: str
) -> None:
    _sign_in_probe(probe_client, login)
    response = probe_client.open(
        "/api/suite/csrf-probe/guarded",
        method=method,
        headers={"X-CSRF-Token": "wrong"},
    )
    _assert_csrf_invalid(response.get_json(), response.status_code)


@pytest.mark.parametrize("method", MUTATING)
def test_guarded_mutation_given_valid_token_returns_200(
    probe_client: FlaskClient, login: LoginFactory, method: str
) -> None:
    csrf = _sign_in_probe(probe_client, login)
    response = probe_client.open(
        "/api/suite/csrf-probe/guarded",
        method=method,
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200


def test_guarded_mutation_given_anonymous_token_with_session_returns_403(
    probe_client: FlaskClient, login: LoginFactory
) -> None:
    anonymous = _token(probe_client)
    _sign_in_probe(probe_client, login)
    response = probe_client.post(
        "/api/suite/csrf-probe/guarded", headers={"X-CSRF-Token": anonymous}
    )
    _assert_csrf_invalid(response.get_json(), response.status_code)


def test_guarded_mutation_given_no_permission_and_no_token_checks_csrf_first(
    probe_client: FlaskClient, login: LoginFactory
) -> None:
    _sign_in_probe(probe_client, login, permissions=[])
    response = probe_client.post("/api/suite/csrf-probe/guarded")
    _assert_csrf_invalid(response.get_json(), response.status_code)


def test_guarded_mutation_given_no_session_returns_401(
    probe_client: FlaskClient,
) -> None:
    token = _token(probe_client)
    response = probe_client.post(
        "/api/suite/csrf-probe/guarded", headers={"X-CSRF-Token": token}
    )
    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def _sign_in_probe(
    probe_client: FlaskClient,
    login: LoginFactory,
    permissions: list[str] | None = None,
) -> str:
    """Log the probe client in (it is the shared `client`); return its CSRF token."""
    del probe_client  # same client as the one `login` signs in
    return login(["roles:manage"] if permissions is None else permissions).csrf
