from flask import Flask
from flask.testing import FlaskClient

from app.core.jobs import service
from app.core.jobs.models import Job
from conftest import LoginFactory, run


def test_get_jobs_only_returns_the_jobs_of_the_owner(
    app: Flask, client: FlaskClient, login: LoginFactory
) -> None:
    mine, other = login(), login()
    maker = app.extensions["core_sessionmaker"]

    async def check() -> None:
        async with maker() as s:
            job = Job(owner_id=mine.user_id, kind="x")
            s.add(job)
            await s.commit()
            assert set(await service.get_jobs(s, mine.user_id, [job.id])) == {job.id}
            assert await service.get_jobs(s, other.user_id, [job.id]) == {}

    run(check())
