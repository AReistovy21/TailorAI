"""P1.12: GET /api/lab/compatibility with the built-in engine registry."""

import uuid

from flask import Flask
from flask.testing import FlaskClient

from app.core.sessions import SESSION_COOKIE, create_session
from conftest import FakeSessionStore

URL = "/api/lab/compatibility"


def _login(client: FlaskClient, store: FakeSessionStore) -> None:
    client.set_cookie(SESSION_COOKIE, create_session(store, uuid.uuid4()))


def test_get_compatibility_given_a_supported_gguf_file_is_enabled(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _login(client, session_store)

    response = client.get(f"{URL}?engine=llama.cpp&weightFile=m-Q4_K_M.gguf")

    assert response.status_code == 200
    assert response.get_json() == {
        "enabled": True,
        "blockedReason": None,
        "weightFormat": "Q4_K_M",
    }


def test_get_compatibility_given_a_format_the_engine_lacks_is_blocked(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _login(client, session_store)

    body = client.get(f"{URL}?engine=llama.cpp&weightFile=model.safetensors").get_json()

    assert body == {
        "enabled": False,
        "blockedReason": "The engine does not support the safetensors format.",
        "weightFormat": "safetensors",
    }


def test_get_compatibility_given_an_unknown_engine_returns_404(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _login(client, session_store)

    response = client.get(f"{URL}?engine=nope&weightFile=m-Q4_K_M.gguf")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "engine_not_found"


def test_get_compatibility_given_unknown_machine_returns_404(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _login(client, session_store)

    response = client.get(
        f"{URL}?engine=llama.cpp&weightFile=m.gguf&machineId={uuid.uuid4()}"
    )

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "machine_not_found"


def test_get_compatibility_given_a_bad_gpu_arch_returns_422(
    app: Flask, client: FlaskClient, session_store: FakeSessionStore
) -> None:
    _login(client, session_store)

    response = client.get(f"{URL}?engine=llama.cpp&weightFile=m.gguf&gpuArch=ampere")

    assert response.status_code == 422


def test_get_compatibility_given_no_session_returns_401(client: FlaskClient) -> None:
    assert client.get(f"{URL}?engine=llama.cpp&weightFile=m.gguf").status_code == 401
