"""P7.2: job log lines up to 16000 characters are stored and streamed whole."""

import json
import time

import pytest
from alembic import command
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.jobs import router
from app.core.jobs.runner import JobContext
from conftest import Login, LoginFactory, alembic_config, run

LIMIT = 16000


def _log_exact(ctx: JobContext) -> None:
    ctx.log("a" * LIMIT)


def _log_over(ctx: JobContext) -> None:
    ctx.log("b" * (LIMIT + 1))


@pytest.fixture(autouse=True)
def handlers(app: Flask, monkeypatch: pytest.MonkeyPatch) -> None:
    app.extensions["lab_job_handlers"] = {"exact": _log_exact, "over": _log_over}
    monkeypatch.setattr(router, "sleep", lambda _seconds: time.sleep(0.01))


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


def _log_lines(client: FlaskClient, owner: Login, kind: str) -> list[str]:
    response = client.post("/api/lab/jobs", json={"kind": kind}, headers=owner.headers)
    job_id = response.get_json()["id"]
    body = client.get(f"/api/lab/jobs/{job_id}/stream").get_data(as_text=True)
    lines = []
    for block in body.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        if fields["event"] == "log":
            lines.append(json.loads(fields["data"])["line"])
    return lines


def test_job_log_given_a_16000_character_line_stores_and_streams_it_whole(
    client: FlaskClient, owner: Login
) -> None:
    assert _log_lines(client, owner, "exact") == ["a" * LIMIT]


def test_job_log_given_a_16001_character_line_cuts_it_at_16000(
    client: FlaskClient, owner: Login
) -> None:
    assert _log_lines(client, owner, "over") == ["b" * LIMIT]


async def _line_type(url: str) -> str:
    engine = create_async_engine(url)
    async with engine.connect() as connection:
        columns = await connection.run_sync(
            lambda sync: inspect(sync).get_columns("job_logs")
        )
    await engine.dispose()
    return str(next(c["type"] for c in columns if c["name"] == "line"))


def test_core_migration_0008_given_downgrade_then_upgrade_switches_the_line_type(
    core_database_url: str,
) -> None:
    assert run(_line_type(core_database_url)) == "TEXT"

    command.downgrade(alembic_config(), "0007")
    assert run(_line_type(core_database_url)) == "VARCHAR(2000)"

    command.upgrade(alembic_config(), "head")
    assert run(_line_type(core_database_url)) == "TEXT"
