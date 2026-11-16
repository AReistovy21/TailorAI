"""POST /api/fit/recommend-preview (TAILOR-80)."""

import hashlib
import secrets
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app.core.sessions import SESSION_TTL_SECONDS, SessionData
from app.core.settings import Settings
from app.fit.auth.csrf import FIT_SESSION_COOKIE, fit_session_key
from app.fit.recommend.tests.snapshot_factory import write_snapshot
from app.main import create_app
from conftest import ALLOWED_ORIGIN, FakeSessionStore

URL = "/api/fit/recommend-preview"
BODY = {
    "departmentName": "Legale",
    "users": 10,
    "licenseType": "apache-2.0",
    "toolCallingRequired": True,
    "contextLengthTokens": 8192,
}


@pytest.fixture
def snapshot_path(tmp_path: Path) -> Path:
    return write_snapshot(tmp_path / "snapshot.duckdb")


@pytest.fixture
def app(
    suite_database_url: str, session_store: FakeSessionStore, snapshot_path: Path
) -> Iterator[Flask]:
    """The app wired to the test snapshot; this feature writes no database rows."""
    settings = Settings(
        suite_database_url=suite_database_url,
        redis_url="redis://unused",
        allowed_origin=ALLOWED_ORIGIN,
        fit_snapshot_path=snapshot_path,
    )
    yield create_app(settings, session_store=session_store)


@pytest.fixture
def fit_headers(client: FlaskClient, session_store: FakeSessionStore) -> dict[str, str]:
    """Store a Fit session for a new user, send its cookie, return the CSRF header."""
    session_id, csrf = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    data = SessionData(user_id=uuid.uuid4(), csrf_token=csrf)
    session_store.set(
        fit_session_key(session_id),
        data.model_dump_json(by_alias=True),
        SESSION_TTL_SECONDS,
    )
    client.set_cookie(FIT_SESSION_COOKIE, session_id)
    return {"X-CSRF-Token": csrf}


def test_recommend_preview_given_session_and_csrf_returns_compatible_configs(
    client: FlaskClient, fit_headers: dict[str, str], snapshot_path: Path
) -> None:
    response = client.post(URL, json=BODY, headers=fit_headers)

    assert response.status_code == 200
    body = response.get_json()
    assert (
        body["snapshotHash"] == hashlib.sha256(snapshot_path.read_bytes()).hexdigest()
    )
    # Repository fit_config.json: vllm overhead 1.5 GB per GPU, mu 0.15, U_sim 3.
    # m-small fp16 on 1x L4: 14 + 3 + 1.5 = 18.5 required, 5.5 free >= 3.6 margin.
    # m-big never fits; m-llama has another license.
    assert body["total"] == 4
    assert [
        (i["modelId"], i["quantization"], i["gpuCount"]) for i in body["items"]
    ] == [
        ("m-small", "fp16", 1),
        ("m-small", "fp16", 2),
        ("m-small", "int4", 1),
        ("m-small", "int4", 2),
    ]
    assert body["items"][0] == {
        "modelId": "m-small",
        "modelName": "Small 8B",
        "quantization": "fp16",
        "gpuId": "l4",
        "gpuName": "NVIDIA L4",
        "gpuCount": 1,
        "vramRequiredGb": 18.5,
        "vramTotalGb": 24.0,
        "marginGb": 3.6,
        "uSim": 3,
    }


def test_recommend_preview_given_limit_and_offset_pages_the_list(
    client: FlaskClient, fit_headers: dict[str, str]
) -> None:
    response = client.post(f"{URL}?limit=1&offset=3", json=BODY, headers=fit_headers)

    body = response.get_json()
    assert body["total"] == 4
    assert [(i["quantization"], i["gpuCount"]) for i in body["items"]] == [("int4", 2)]


def test_recommend_preview_given_nothing_fits_returns_empty_list(
    client: FlaskClient, fit_headers: dict[str, str]
) -> None:
    response = client.post(URL, json={**BODY, "users": 1000}, headers=fit_headers)

    assert response.status_code == 200
    assert response.get_json()["items"] == []
    assert response.get_json()["total"] == 0


def test_recommend_preview_given_no_session_returns_401_without_running_engine(
    client: FlaskClient, snapshot_path: Path
) -> None:
    csrf = client.get("/api/fit/auth/csrf").get_json()["csrfToken"]
    snapshot_path.unlink()  # the engine would fail with 500 if it ran

    response = client.post(URL, json=BODY, headers={"X-CSRF-Token": csrf})

    assert response.status_code == 401
    assert response.get_json()["detail"]["code"] == "not_authenticated"


def test_recommend_preview_given_missing_csrf_returns_403_without_running_engine(
    client: FlaskClient, fit_headers: dict[str, str], snapshot_path: Path
) -> None:
    snapshot_path.unlink()

    response = client.post(URL, json=BODY)

    assert response.status_code == 403
    assert response.get_json()["detail"]["code"] == "csrf_invalid"


def test_recommend_preview_given_wrong_csrf_returns_403(
    client: FlaskClient, fit_headers: dict[str, str]
) -> None:
    response = client.post(URL, json=BODY, headers={"X-CSRF-Token": "forged"})

    assert response.status_code == 403


def test_recommend_preview_given_invalid_body_returns_422(
    client: FlaskClient, fit_headers: dict[str, str]
) -> None:
    response = client.post(
        URL, json={**BODY, "users": 0, "role": "admin"}, headers=fit_headers
    )

    assert response.status_code == 422
    locs = [item["loc"] for item in response.get_json()["detail"]]
    assert ["body", "users"] in locs
    assert ["body", "role"] in locs


def test_recommend_preview_given_invalid_limit_returns_422(
    client: FlaskClient, fit_headers: dict[str, str]
) -> None:
    response = client.post(f"{URL}?limit=0", json=BODY, headers=fit_headers)

    assert response.status_code == 422
    assert response.get_json()["detail"][0]["loc"] == ["query", "limit"]
