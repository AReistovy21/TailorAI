"""API tests for the user's Hugging Face token (P1c.8a)."""

import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.hf_token.crypto import TokenCipher
from conftest import FakeSessionStore, Login, create_user, run, sessionmaker_of, sign_in

URL = "/api/auth/hf-token"
TOKEN = "hf_secret_value_123"


def _login(
    app: Flask, client: FlaskClient, store: FakeSessionStore, email: str = "a@fit.io"
) -> Login:
    return sign_in(client, store, create_user(app, email, "Strong-password-1!"))


def _put(client: FlaskClient, login: Login, token: str = TOKEN) -> int:
    return client.put(URL, json={"token": token}, headers=login.headers).status_code


def test_hf_token_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.get(URL).status_code == 401


def test_get_given_no_token_says_not_set(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _login(app, client, session_store)

    assert client.get(URL).get_json() == {"isSet": False}


def test_put_saves_token_and_never_returns_it(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)

    response = client.put(URL, json={"token": TOKEN}, headers=login.headers)

    assert response.status_code == 200
    assert response.get_json() == {"isSet": True}
    assert TOKEN not in client.get(URL).get_data(as_text=True)


def test_put_stores_ciphertext_not_the_token(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)
    _put(client, login)

    async def _read() -> str:
        async with sessionmaker_of(app)() as session:
            row = await session.execute(text("SELECT ciphertext FROM user_hf_tokens"))
            return str(row.scalar_one())

    stored = run(_read())
    cipher: TokenCipher = app.extensions["hf_token_cipher"]
    assert TOKEN not in stored
    assert cipher.decrypt(stored) == TOKEN


def test_put_given_token_the_hub_rejects_returns_422_and_saves_nothing(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)

    response = client.put(URL, json={"token": "bad"}, headers=login.headers)

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_hf_token"
    assert client.get(URL).get_json() == {"isSet": False}


def test_put_given_non_ascii_token_returns_422(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)

    response = client.put(URL, json={"token": "hf_tökén"}, headers=login.headers)

    assert response.status_code == 422


def test_put_replaces_the_previous_token(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)
    _put(client, login)

    assert _put(client, login, "hf_second_token") == 200
    assert client.get(URL).get_json() == {"isSet": True}


def test_put_given_blank_or_unknown_field_returns_422(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)

    assert (
        client.put(URL, json={"token": "  "}, headers=login.headers).status_code == 422
    )
    assert (
        client.put(
            URL, json={"token": TOKEN, "x": 1}, headers=login.headers
        ).status_code
        == 422
    )


def test_put_without_csrf_token_returns_403(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _login(app, client, session_store)

    assert client.put(URL, json={"token": TOKEN}).status_code == 403


def test_delete_removes_the_token(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)
    _put(client, login)

    assert client.delete(URL, headers=login.headers).status_code == 204
    assert client.get(URL).get_json() == {"isSet": False}


def test_token_of_one_user_is_not_visible_to_another(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _put(client, _login(app, client, session_store, "a@fit.io"))

    _login(app, client, session_store, "b@fit.io")

    assert client.get(URL).get_json() == {"isSet": False}


def test_put_without_server_key_returns_503(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)
    app.extensions["hf_token_cipher"] = None

    response = client.put(URL, json={"token": TOKEN}, headers=login.headers)

    assert response.status_code == 503
    assert response.get_json()["detail"]["code"] == "hf_token_unavailable"


def test_get_given_the_server_key_changed_says_not_set(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _put(client, _login(app, client, session_store))
    app.extensions["hf_token_cipher"] = TokenCipher(Fernet.generate_key().decode())

    assert client.get(URL).get_json() == {"isSet": False}


def test_delete_without_csrf_token_returns_403(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _put(client, _login(app, client, session_store))

    assert client.delete(URL).status_code == 403
    assert client.get(URL).get_json() == {"isSet": True}


class _RecordingHub:
    """Stands in for the Hub: remembers which token each client was built with."""

    tokens: list[str | None] = []

    def __init__(self, token: str | None) -> None:
        self.tokens.append(token)

    def search_models(self, **_: object) -> list[dict[str, object]]:
        return []


def test_catalog_uses_each_users_own_token_and_never_another_users(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.lab.hf_connector.user_client.UrllibHubClient", _RecordingHub
    )
    _RecordingHub.tokens = []
    _put(client, _login(app, client, session_store, "a@fit.io"), "hf_token_of_a")
    client.get("/api/lab/catalog/models?family=llm")
    _login(app, client, session_store, "b@fit.io")
    app.extensions["lab_hub_client"] = _RecordingHub(None)
    _RecordingHub.tokens = []

    response = client.get("/api/lab/catalog/models?family=llm")

    assert response.status_code == 200
    assert _RecordingHub.tokens == []  # user b has none: the server client is used


def test_put_given_too_many_saves_returns_429(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    login = _login(app, client, session_store)

    statuses = [_put(client, login, "bad") for _ in range(11)]

    assert statuses == [422] * 10 + [429]
