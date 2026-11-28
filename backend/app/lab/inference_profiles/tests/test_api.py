"""P2.10b: inference profile routes (needs the core and lab test database URLs)."""

import os
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.main import create_app
from conftest import (
    ALLOWED_ORIGIN,
    BACKEND_DIR,
    FakeMailer,
    FakeSessionStore,
    LoginFactory,
    run,
)

URL = "/api/lab/inference-profiles"
BODY = {"name": "fast", "engine": "llama.cpp"}


@pytest.fixture
def lab_url() -> str:
    url = os.environ.get("TEST_LAB_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_LAB_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["LAB_DATABASE_URL"] = url
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab"), "head")

    async def clean() -> None:
        async with build_lab_sessionmaker(url)() as s:
            await s.execute(text("TRUNCATE inference_profiles"))
            await s.commit()

    run(clean())
    return url


@pytest.fixture
def app(
    core_database_url: str,
    lab_url: str,
    tmp_path: Path,
    session_store: FakeSessionStore,
    mailer: FakeMailer,
) -> Iterator[Flask]:
    settings = Settings(
        core_database_url=core_database_url,
        lab_database_url=lab_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        lab_data_dir=tmp_path,
        hf_token_key=Fernet.generate_key().decode(),
    )
    yield create_app(settings, session_store=session_store, mailer=mailer)


def create(
    client: FlaskClient, headers: dict[str, str], **extra: object
) -> dict[str, Any]:
    response = client.post(URL, json={**BODY, **extra}, headers=headers)
    assert response.status_code == 201, response.get_json()
    return dict(response.get_json())


def test_create_given_a_valid_body_returns_201_with_the_contract_shape(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = client.post(
        URL,
        json={**BODY, "kvCacheType": "q8_0", "cudaGraphs": True, "temperature": 0.5},
        headers=session.headers,
    )
    assert response.status_code == 201
    body = response.get_json()
    assert set(body) == {
        "id",
        "name",
        "engine",
        "kvCacheType",
        "cudaGraphs",
        "contextSize",
        "temperature",
        "topP",
        "topK",
        "createdAt",
        "updatedAt",
    }
    assert body["kvCacheType"] == "q8_0" and body["cudaGraphs"] is True
    assert body["temperature"] == 0.5 and body["topK"] is None
    uuid.UUID(body["id"])


def test_create_given_a_bad_body_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = client.post(URL, json={"name": "x"}, headers=session.headers)
    assert response.status_code == 422
    assert isinstance(response.get_json()["detail"], list)


def test_create_given_an_unknown_engine_returns_404_engine_not_found(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = client.post(URL, json={**BODY, "engine": "nope"}, headers=session.headers)
    assert response.status_code == 404
    assert response.get_json()["detail"]["code"] == "engine_not_found"


def test_create_given_a_kv_type_the_engine_lacks_returns_422_profile_invalid(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = client.post(
        URL, json={**BODY, "kvCacheType": "bogus"}, headers=session.headers
    )
    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "profile_invalid"


def test_create_given_cuda_graphs_on_an_engine_without_them_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = client.post(
        URL,
        json={"name": "t", "engine": "transformers", "cudaGraphs": True},
        headers=session.headers,
    )
    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "profile_invalid"


def test_create_given_a_duplicate_name_returns_409_but_another_user_may_reuse_it(
    client: FlaskClient, login: LoginFactory
) -> None:
    first = login()
    create(client, first.headers)
    response = client.post(URL, json=BODY, headers=first.headers)
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "profile_name_taken"
    second = login()
    assert client.post(URL, json=BODY, headers=second.headers).status_code == 201


def test_list_given_profiles_returns_newest_first_with_total_and_paging(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    for name in ("a", "b", "c"):
        create(client, session.headers, name=name)
    body = client.get(f"{URL}?limit=2&offset=0").get_json()
    assert body["total"] == 3 and [i["name"] for i in body["items"]] == ["c", "b"]
    rest = client.get(f"{URL}?limit=2&offset=2").get_json()
    assert [i["name"] for i in rest["items"]] == ["a"]
    assert client.get(f"{URL}?limit=101").status_code == 422


def test_list_given_another_users_profiles_does_not_show_them(
    client: FlaskClient, login: LoginFactory
) -> None:
    create(client, login().headers)
    login()
    assert client.get(URL).get_json() == {"items": [], "total": 0}


def test_get_given_own_profile_returns_it_and_foreign_or_missing_is_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    created = create(client, login().headers)
    assert client.get(f"{URL}/{created['id']}").get_json() == created
    login()
    for pid in (created["id"], str(uuid.uuid4())):
        response = client.get(f"{URL}/{pid}")
        assert response.status_code == 404
        assert response.get_json()["detail"]["code"] == "profile_not_found"
    assert client.get(f"{URL}/not-a-uuid").status_code == 422


def test_patch_given_some_fields_changes_only_those_and_null_clears(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    created = create(client, session.headers, temperature=0.7, topK=40)
    response = client.patch(
        f"{URL}/{created['id']}",
        json={"topK": None, "name": "slow"},
        headers=session.headers,
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["name"] == "slow" and body["topK"] is None
    assert body["temperature"] == 0.7 and body["engine"] == "llama.cpp"


def test_patch_given_an_empty_body_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    created = create(client, session.headers)
    response = client.patch(f"{URL}/{created['id']}", json={}, headers=session.headers)
    assert response.status_code == 422


def test_patch_given_a_taken_name_returns_409(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    create(client, session.headers, name="a")
    other = create(client, session.headers, name="b")
    response = client.patch(
        f"{URL}/{other['id']}", json={"name": "a"}, headers=session.headers
    )
    assert response.status_code == 409
    assert response.get_json()["detail"]["code"] == "profile_name_taken"


def test_patch_given_a_change_that_makes_it_invalid_returns_422_and_keeps_it(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    created = create(client, session.headers, cudaGraphs=True)
    one = f"{URL}/{created['id']}"
    response = client.patch(one, json={"engine": "transformers"}, headers=session.headers)
    assert response.status_code == 422
    assert response.get_json()["detail"]["code"] == "profile_invalid"
    assert client.get(one).get_json() == created
    unknown = client.patch(one, json={"engine": "nope"}, headers=session.headers)
    assert unknown.status_code == 404
    assert unknown.get_json()["detail"]["code"] == "engine_not_found"


def test_patch_and_delete_given_a_foreign_or_missing_profile_return_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    created = create(client, login().headers)
    other = login()
    for pid in (created["id"], str(uuid.uuid4())):
        patch = client.patch(f"{URL}/{pid}", json={"name": "z"}, headers=other.headers)
        assert patch.status_code == 404
        assert client.delete(f"{URL}/{pid}", headers=other.headers).status_code == 404


def test_delete_given_own_profile_returns_204_then_404(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    one = f"{URL}/{create(client, session.headers)['id']}"
    assert client.delete(one, headers=session.headers).status_code == 204
    assert client.get(one).status_code == 404
    assert client.delete(one, headers=session.headers).status_code == 404


def test_mutating_calls_without_a_csrf_token_return_403(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    one = f"{URL}/{create(client, session.headers)['id']}"
    assert client.post(URL, json=BODY).status_code == 403
    assert client.patch(one, json={"name": "z"}).status_code == 403
    assert client.delete(one).status_code == 403


def test_get_endpoints_without_a_session_return_401(client: FlaskClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.get(f"{URL}/{uuid.uuid4()}").status_code == 401


def test_routes_match_the_contract(app: Flask) -> None:
    rules = {
        (m, r.rule)
        for r in app.url_map.iter_rules()
        for m in (r.methods or set()) - {"HEAD", "OPTIONS"}
        if r.rule.startswith(URL)
    }
    assert rules == {
        ("GET", URL),
        ("POST", URL),
        ("GET", f"{URL}/<uuid:profile_id>"),
        ("PATCH", f"{URL}/<uuid:profile_id>"),
        ("DELETE", f"{URL}/<uuid:profile_id>"),
    } or rules == {
        ("GET", URL),
        ("POST", URL),
        ("GET", f"{URL}/<profile_id>"),
        ("PATCH", f"{URL}/<profile_id>"),
        ("DELETE", f"{URL}/<profile_id>"),
    }


def test_migration_0004_given_downgrade_then_upgrade_restores_the_table(
    lab_url: str,
) -> None:
    config = Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab")

    async def tables() -> set[str]:
        async with build_lab_sessionmaker(lab_url)() as s:
            rows = await s.execute(
                text("select table_name from information_schema.tables")
            )
            return {r[0] for r in rows}

    command.downgrade(config, "-1")
    assert "inference_profiles" not in run(tables())
    command.upgrade(config, "head")
    assert "inference_profiles" in run(tables())
