"""API tests of the cloud providers routes (P11.8b and P11.8f)."""

import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.hf_token.crypto import TokenCipher
from app.lab.machines.providers.registry import ProviderRegistry
from app.lab.machines.providers.tests.fake_provider import GOOD_KEY, FakeProvider
from conftest import FakeSessionStore, Login, create_user, run, sessionmaker_of, sign_in

BASE = "/api/lab/machines/providers"
CREDS = {"credentials": {"api_key": GOOD_KEY}}


@pytest.fixture
def runpod(app: Flask) -> FakeProvider:
    provider = FakeProvider("runpod")
    registry = ProviderRegistry()
    registry.register(provider)
    registry.register(FakeProvider("modal", stop_start=False))
    app.extensions["lab_providers"] = registry
    return provider


def _login(
    app: Flask, client: FlaskClient, store: FakeSessionStore, email: str = "a@fit.io"
) -> Login:
    return sign_in(client, store, create_user(app, email, "Strong-password-1!"))


def _connect(client: FlaskClient, login: Login, provider: str = "runpod") -> int:
    return client.put(
        f"{BASE}/{provider}/credentials", json=CREDS, headers=login.headers
    ).status_code


def test_every_route_given_no_session_returns_401(
    client: FlaskClient, runpod: FakeProvider
) -> None:
    assert client.get(BASE).status_code == 401
    assert client.get(f"{BASE}/runpod/instances").status_code == 401


def test_list_providers_says_which_are_connected_and_never_returns_keys(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)

    response = client.get(BASE)

    items = {item["id"]: item for item in response.get_json()["items"]}
    assert response.get_json()["total"] == 2
    assert items["runpod"]["isConnected"] is True
    assert items["runpod"]["authFields"] == ["api_key"]
    assert items["modal"]["isConnected"] is False
    assert items["modal"]["supportsStopStart"] is False
    assert GOOD_KEY not in response.get_data(as_text=True)


def test_put_credentials_validates_with_the_provider_and_stores_ciphertext(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)

    response = client.put(
        f"{BASE}/runpod/credentials", json=CREDS, headers=login.headers
    )

    assert response.status_code == 200
    assert response.get_json()["isConnected"] is True
    assert GOOD_KEY not in response.get_data(as_text=True)
    assert runpod.calls[0] == ("validate", {"api_key": GOOD_KEY})

    async def _stored() -> str:
        async with sessionmaker_of(app)() as session:
            row = await session.execute(
                text("SELECT ciphertext FROM provider_credentials")
            )
            return str(row.scalar_one())

    stored = run(_stored())
    cipher: TokenCipher = app.extensions["hf_token_cipher"]
    assert GOOD_KEY not in stored
    assert cipher.decrypt(stored) is not None


def test_put_credentials_given_keys_the_provider_rejects_returns_422_and_saves_nothing(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)

    response = client.put(
        f"{BASE}/runpod/credentials",
        json={"credentials": {"api_key": "wrong"}},
        headers=login.headers,
    )

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_provider_credentials"
    providers = {i["id"]: i for i in client.get(BASE).get_json()["items"]}
    assert providers["runpod"]["isConnected"] is False


def test_put_credentials_given_wrong_field_names_returns_422_and_skips_the_provider(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)

    response = client.put(
        f"{BASE}/runpod/credentials",
        json={"credentials": {"token_id": "x"}},
        headers=login.headers,
    )

    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "invalid_credential_fields"
    assert runpod.calls == []


def test_put_credentials_given_unknown_provider_returns_404(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)

    response = client.put(f"{BASE}/aws/credentials", json=CREDS, headers=login.headers)

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "provider_not_found"


def test_put_credentials_without_csrf_token_returns_403(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    _login(app, client, session_store)

    assert client.put(f"{BASE}/runpod/credentials", json=CREDS).status_code == 403


def test_put_credentials_given_too_many_saves_returns_429(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    bad = {"credentials": {"api_key": "wrong"}}

    statuses = [
        client.put(
            f"{BASE}/runpod/credentials", json=bad, headers=login.headers
        ).status_code
        for _ in range(11)
    ]

    assert statuses == [422] * 10 + [429]


def test_put_credentials_given_a_provider_that_is_down_returns_503(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    from app.lab.machines.providers.errors import ProviderUnavailableError

    def boom(creds: object) -> object:
        raise ProviderUnavailableError()

    runpod.validate_credentials = boom  # type: ignore[method-assign,assignment]  # test double
    login = _login(app, client, session_store)

    response = client.put(
        f"{BASE}/runpod/credentials", json=CREDS, headers=login.headers
    )

    assert response.status_code == 503
    assert response.get_json()["detail"]["code"] == "provider_unavailable"


def test_delete_credentials_disconnects(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)

    assert (
        client.delete(f"{BASE}/runpod/credentials", headers=login.headers).status_code
        == 204
    )

    providers = {i["id"]: i for i in client.get(BASE).get_json()["items"]}
    assert providers["runpod"]["isConnected"] is False


def test_delete_credentials_without_csrf_token_returns_403(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    _login(app, client, session_store)

    assert client.delete(f"{BASE}/runpod/credentials").status_code == 403


def test_credentials_of_one_user_are_not_used_for_another(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    _connect(client, _login(app, client, session_store, "a@fit.io"))

    _login(app, client, session_store, "b@fit.io")

    assert client.get(f"{BASE}/runpod/instances").status_code == 404
    providers = {i["id"]: i for i in client.get(BASE).get_json()["items"]}
    assert providers["runpod"]["isConnected"] is False


def test_list_instances_given_no_keys_returns_404_provider_not_connected(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    _login(app, client, session_store)

    response = client.get(f"{BASE}/runpod/instances")

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "provider_not_connected"


def test_list_instances_calls_the_provider_with_the_saved_keys(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)

    response = client.get(f"{BASE}/runpod/instances")

    body = response.get_json()
    assert response.status_code == 200
    assert body["total"] == 1
    assert body["items"][0]["instanceId"] == "i-1"
    assert body["items"][0]["hourlyCostUsd"] == 0.4
    assert runpod.calls[-1] == ("list", {"api_key": GOOD_KEY})


def test_start_then_stop_an_instance(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)

    started = client.post(f"{BASE}/runpod/instances/i-1/start", headers=login.headers)
    stopped = client.post(f"{BASE}/runpod/instances/i-1/stop", headers=login.headers)

    assert started.status_code == 200
    assert started.get_json()["status"] == "running"
    assert stopped.status_code == 204
    assert runpod.instances["i-1"].status == "stopped"


def test_start_given_an_unknown_instance_returns_404(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)

    response = client.post(f"{BASE}/runpod/instances/nope/start", headers=login.headers)

    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "instance_not_found"


def test_stop_on_a_provider_without_stop_returns_409(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login, "modal")

    response = client.post(f"{BASE}/modal/instances/i-1/stop", headers=login.headers)

    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "operation_not_supported"


def test_start_and_stop_without_csrf_token_return_403(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)

    assert client.post(f"{BASE}/runpod/instances/i-1/start").status_code == 403
    assert client.post(f"{BASE}/runpod/instances/i-1/stop").status_code == 403
    assert runpod.instances["i-1"].status == "stopped"


def test_put_credentials_given_a_non_ascii_secret_returns_422(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)

    response = client.put(
        f"{BASE}/runpod/credentials",
        json={"credentials": {"api_key": "key-€"}},
        headers=login.headers,
    )

    assert response.status_code == 422
    assert runpod.calls == []


def test_put_credentials_without_a_server_key_returns_503(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    app.extensions["hf_token_cipher"] = None

    response = client.put(
        f"{BASE}/runpod/credentials", json=CREDS, headers=login.headers
    )

    assert response.status_code == 503
    assert response.get_json()["detail"]["code"] == "credentials_unavailable"
    assert runpod.calls == []


def test_changed_server_key_shows_the_provider_as_not_connected(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)
    app.extensions["hf_token_cipher"] = TokenCipher(Fernet.generate_key().decode())

    providers = {i["id"]: i for i in client.get(BASE).get_json()["items"]}

    assert providers["runpod"]["isConnected"] is False
    assert client.get(f"{BASE}/runpod/instances").status_code == 404


def test_a_key_revoked_after_saving_returns_422_on_list_start_and_stop(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    from app.lab.machines.providers.errors import InvalidProviderCredentialsError

    login = _login(app, client, session_store)
    _connect(client, login)

    def revoked(*args: object) -> object:
        raise InvalidProviderCredentialsError()

    runpod.list_instances = revoked  # type: ignore[method-assign,assignment]  # test double
    runpod.start_instance = revoked  # type: ignore[method-assign,assignment]  # test double
    runpod.stop_instance = revoked  # type: ignore[method-assign,assignment]  # test double

    responses = [
        client.get(f"{BASE}/runpod/instances"),
        client.post(f"{BASE}/runpod/instances/i-1/start", headers=login.headers),
        client.post(f"{BASE}/runpod/instances/i-1/stop", headers=login.headers),
    ]

    assert [r.status_code for r in responses] == [422, 422, 422]
    assert {r.get_json()["detail"]["code"] for r in responses} == {
        "invalid_provider_credentials"
    }


def test_keys_never_reach_the_log(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
    caplog: pytest.LogCaptureFixture,
) -> None:
    login = _login(app, client, session_store)

    with caplog.at_level("DEBUG"):
        _connect(client, login)
        client.put(
            f"{BASE}/runpod/credentials",
            json={"credentials": {"api_key": "wrong-secret-xyz"}},
            headers=login.headers,
        )

    assert GOOD_KEY not in caplog.text
    assert "wrong-secret-xyz" not in caplog.text


def test_two_saves_in_a_row_keep_one_row_with_the_latest_keys(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)
    _connect(client, login)

    async def _count() -> int:
        async with sessionmaker_of(app)() as session:
            rows = await session.execute(
                text("SELECT count(*) FROM provider_credentials")
            )
            return int(rows.scalar_one())

    assert run(_count()) == 1


def test_list_instances_returns_the_optional_details_with_safe_defaults(
    app: Flask,
    client: FlaskClient,
    session_store: FakeSessionStore,
    runpod: FakeProvider,
) -> None:
    login = _login(app, client, session_store)
    _connect(client, login)

    item = client.get(f"{BASE}/runpod/instances").get_json()["items"][0]

    assert item["agentStatus"] == "offline"
    assert item["models"] == []
    for field in (
        "gpuCount",
        "ramGb",
        "vcpuCount",
        "diskGb",
        "uptimeSeconds",
        "cudaVersion",
    ):
        assert item[field] is None
