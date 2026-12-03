"""P5.1: calibration sets (API tests need the core and lab test database URLs)."""

from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text

from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.calibration.service import PROFILES, mix
from app.lab.quantization.datasets import dataset_hash, resolve_dataset_file
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401  # fixtures
    app,
    data_dir,
    lab_url,
)
from conftest import LoginFactory, run

URL = "/api/lab/calibration-sets"
DOMAIN = [f"domain line {i}" for i in range(50)]
GENERAL = [f"general line {i}" for i in range(50)]


def _share(text_: str) -> float:
    lines = text_.splitlines()
    return sum(1 for line in lines if line.startswith("domain")) / len(lines)


@pytest.mark.parametrize("share", [0.0, 0.3, 0.7, 1.0])
def test_mix_given_a_share_keeps_the_ratio_within_tolerance(share: float) -> None:
    assert abs(_share(mix(DOMAIN, GENERAL, share, seed=1, total=200)) - share) <= 0.01


def test_mix_given_the_same_seed_is_deterministic_and_another_seed_differs() -> None:
    a = mix(DOMAIN, GENERAL, 0.7, seed=1, total=100)
    assert a == mix(DOMAIN, GENERAL, 0.7, seed=1, total=100)
    assert a != mix(DOMAIN, GENERAL, 0.7, seed=2, total=100)


def test_profiles_registry_has_a_bundled_file_for_each_profile() -> None:
    assert set(PROFILES) == {"programmer", "finance", "hr"}
    for entry in PROFILES.values():
        assert len(entry.domain_file.read_text("utf-8").splitlines()) >= 40
        assert len(entry.general_file.read_text("utf-8").splitlines()) >= 40


@pytest.fixture(autouse=True)
def clean_sets(lab_url: str) -> None:  # noqa: F811  # fixture of the imported module
    async def clean() -> None:
        async with build_lab_sessionmaker(lab_url)() as s:
            await s.execute(text("TRUNCATE calibration_sets"))
            await s.commit()

    run(clean())


def test_create_given_a_profile_writes_a_dataset_usable_by_name(
    client: FlaskClient, login: LoginFactory, data_dir: Path  # noqa: F811
) -> None:
    session = login()
    response = client.post(URL, json={"profile": "finance"}, headers=session.headers)
    assert response.status_code == 201
    body = response.get_json()
    assert body["profile"] == "finance" and body["domainShare"] == 0.7
    path = resolve_dataset_file(data_dir, body["name"])
    assert dataset_hash(path) == body["sha256"]
    assert "path" not in body and "ownerId" not in body


def test_create_given_a_domain_share_returns_it(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    body = {"profile": "hr", "domainShare": 0.5}
    response = client.post(URL, json=body, headers=session.headers)
    assert response.status_code == 201 and response.get_json()["domainShare"] == 0.5


@pytest.mark.parametrize(
    "body", [{"profile": "chef"}, {"profile": "hr", "domainShare": 1.5}, {}]
)
def test_create_given_invalid_input_returns_422(
    client: FlaskClient, login: LoginFactory, body: dict[str, object]
) -> None:
    session = login()
    assert client.post(URL, json=body, headers=session.headers).status_code == 422


def test_list_returns_only_the_callers_sets(
    app: Flask, client: FlaskClient, login: LoginFactory  # noqa: F811
) -> None:
    mine = login()
    client.post(URL, json={"profile": "hr"}, headers=mine.headers)
    client.post(URL, json={"profile": "finance"}, headers=mine.headers)
    other = login()
    client.post(URL, json={"profile": "programmer"}, headers=other.headers)
    body = client.get(f"{URL}?limit=1").get_json()
    assert body["total"] == 1 and body["items"][0]["profile"] == "programmer"


def test_list_without_a_session_returns_401(client: FlaskClient) -> None:
    assert client.get(URL).status_code == 401
