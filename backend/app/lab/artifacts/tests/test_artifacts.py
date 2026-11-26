"""P2.4: the Lab database and the artifact table (needs TEST_LAB_DATABASE_URL)."""

import os
import uuid
from collections.abc import Callable, Coroutine

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.lab import build_lab_sessionmaker
from app.lab.artifacts.models import Artifact
from conftest import BACKEND_DIR, run

HASH = "a" * 64


@pytest.fixture
def lab_url() -> str:
    url = os.environ.get("TEST_LAB_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_LAB_DATABASE_URL to a disposable PostgreSQL database")
    os.environ["LAB_DATABASE_URL"] = url
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini"), ini_section="lab"), "head")
    return url


def in_clean_session(
    url: str, body: Callable[[AsyncSession], Coroutine[object, object, None]]
) -> None:
    async def go() -> None:
        async with build_lab_sessionmaker(url)() as s:
            await s.execute(text("TRUNCATE artifacts"))
            await s.commit()
            await body(s)

    run(go())


def make(**kw: object) -> Artifact:
    base: dict[str, object] = {
        "owner_id": uuid.uuid4(),
        "source_model": "org/model",
        "method": "gguf",
        "format": "Q4_K_M",
        "recipe_hash": HASH,
        "path": "artifacts/x.gguf",
        "size_bytes": 10,
        "sha256": HASH,
    }
    return Artifact(**{**base, **kw})


def test_artifact_given_valid_row_is_saved_with_defaults(lab_url: str) -> None:
    async def body(s: AsyncSession) -> None:
        a = make()
        s.add(a)
        await s.commit()
        assert a.id is not None and a.created_at is not None

    in_clean_session(lab_url, body)


def test_artifact_given_same_owner_and_sha_twice_is_rejected(lab_url: str) -> None:
    async def body(s: AsyncSession) -> None:
        owner = uuid.uuid4()
        s.add(make(owner_id=owner))
        await s.commit()
        s.add(make(owner_id=owner, path="artifacts/y.gguf"))
        with pytest.raises(IntegrityError):
            await s.commit()

    in_clean_session(lab_url, body)


def test_artifact_given_negative_size_is_rejected(lab_url: str) -> None:
    async def body(s: AsyncSession) -> None:
        s.add(make(size_bytes=-1))
        with pytest.raises(IntegrityError):
            await s.commit()

    in_clean_session(lab_url, body)
