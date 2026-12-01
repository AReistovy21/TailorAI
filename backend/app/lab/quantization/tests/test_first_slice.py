"""P2.5: first vertical slice with a fake quantizer (needs TEST_LAB_DATABASE_URL)."""

import asyncio
import hashlib
import os
import uuid
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any, cast

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.db.lab import build_lab_sessionmaker
from app.lab.artifacts.hashing import hash_artifact
from app.lab.artifacts.models import Artifact
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.service import run_quantization
from app.lab.recipes.schema import Recipe
from conftest import BACKEND_DIR, run

OWNER = uuid.UUID("00000000-0000-0000-0000-0000000000aa")
RECIPE = Recipe(source_model="tiny/model", method="fake", format="Q4_K_M")
CONTENT = b"gguf-bytes"


class FakeJob:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def log(self, line: str) -> None:
        self.lines.append(line)


class FakeQuantizer:
    metadata = PluginMetadata("fake", frozenset({"Q4_K_M"}), "none", "cpu", 1)

    def __init__(self, out: Path, verified: bool = True) -> None:
        self.out, self.verified = out, verified

    def can_handle(self, recipe: Recipe) -> bool:
        return True

    def estimate(self, recipe: Recipe) -> Estimate:
        return Estimate(size_bytes=len(CONTENT), seconds=1)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        job.log("quantizing")
        self.out.parent.mkdir(parents=True, exist_ok=True)
        self.out.write_bytes(CONTENT)
        return self.out

    def verify(self, artifact: Path) -> bool:
        return self.verified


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


def registry(plugin: FakeQuantizer) -> PluginRegistry:
    reg = PluginRegistry()
    reg.register(plugin)
    return reg


async def count(s: AsyncSession) -> int:
    return await s.scalar(select(func.count()).select_from(Artifact)) or 0


def test_run_given_a_verified_file_registers_the_artifact(
    lab_url: str, tmp_path: Path
) -> None:
    plugin = FakeQuantizer(tmp_path / "artifacts" / "out.gguf")
    job = FakeJob()

    async def body(s: AsyncSession) -> None:
        a = await run_quantization(
            s, registry(plugin), tmp_path, OWNER, RECIPE, cast(JobContext, job)
        )
        assert a.owner_id == OWNER and a.recipe_hash == RECIPE.hash()
        assert a.source_model == "tiny/model" and a.format == "Q4_K_M"
        assert a.path == "artifacts/out.gguf"  # relative to the data directory
        assert a.size_bytes == len(CONTENT)
        assert a.sha256 == hashlib.sha256(CONTENT).hexdigest()
        assert job.lines == ["quantizing"]

    in_clean_session(lab_url, body)


def test_run_given_a_failed_verification_raises_and_saves_nothing(
    lab_url: str, tmp_path: Path
) -> None:
    plugin = FakeQuantizer(tmp_path / "artifacts" / "out.gguf", verified=False)

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        with pytest.raises(DomainError) as err:
            await run_quantization(s, registry(plugin), tmp_path, OWNER, RECIPE, job)
        assert err.value.code == "artifact_verification_failed"
        assert await count(s) == 0
        assert not plugin.out.exists()  # no orphan left on disk

    in_clean_session(lab_url, body)


def test_run_given_a_path_outside_the_data_dir_raises_and_saves_nothing(
    lab_url: str, tmp_path: Path
) -> None:
    data = tmp_path / "data"
    data.mkdir()
    plugin = FakeQuantizer(tmp_path / "elsewhere.gguf")

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        with pytest.raises(DomainError) as err:
            await run_quantization(s, registry(plugin), data, OWNER, RECIPE, job)
        assert err.value.code == "artifact_outside_data_dir"
        assert await count(s) == 0

    in_clean_session(lab_url, body)


def test_run_given_the_same_result_twice_returns_the_existing_artifact(
    lab_url: str, tmp_path: Path
) -> None:
    plugin = FakeQuantizer(tmp_path / "out.gguf")

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        reg = registry(plugin)
        first = await run_quantization(s, reg, tmp_path, OWNER, RECIPE, job)
        second = await run_quantization(s, reg, tmp_path, OWNER, RECIPE, job)
        assert second.id == first.id
        assert await count(s) == 1

    in_clean_session(lab_url, body)


def test_run_given_a_recipe_no_plugin_handles_raises_not_found(
    lab_url: str, tmp_path: Path
) -> None:
    other = Recipe(source_model="a/b", method="awq", format="Q4_K_M")

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        reg = registry(FakeQuantizer(tmp_path / "o"))
        with pytest.raises(DomainError) as err:
            await run_quantization(s, reg, tmp_path, OWNER, other, job)
        assert err.value.code == "quantizer_not_found"

    in_clean_session(lab_url, body)


class FolderQuantizer(FakeQuantizer):
    metadata = PluginMetadata(
        "fake", frozenset({"Q4_K_M"}), "none", "cpu", 1, output="folder"
    )

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / "config.json").write_bytes(b"{}")
        (self.out / "model.safetensors").write_bytes(CONTENT)
        return self.out


def test_run_given_a_folder_registers_one_artifact_with_the_manifest_hash(
    lab_url: str, tmp_path: Path
) -> None:
    plugin = FolderQuantizer(tmp_path / "artifacts" / "out-fp8")

    async def body(s: AsyncSession) -> None:
        a = await run_quantization(
            s, registry(plugin), tmp_path, OWNER, RECIPE, cast(JobContext, FakeJob())
        )
        assert a.is_folder is True
        assert a.path == "artifacts/out-fp8"
        assert a.size_bytes == len(CONTENT) + 2
        assert a.sha256 == hash_artifact(tmp_path / "artifacts" / "out-fp8").sha256
        assert await count(s) == 1

    in_clean_session(lab_url, body)


def test_run_given_a_file_leaves_is_folder_false(lab_url: str, tmp_path: Path) -> None:
    plugin = FakeQuantizer(tmp_path / "artifacts" / "out.gguf")

    async def body(s: AsyncSession) -> None:
        a = await run_quantization(
            s, registry(plugin), tmp_path, OWNER, RECIPE, cast(JobContext, FakeJob())
        )
        assert a.is_folder is False

    in_clean_session(lab_url, body)


def test_run_given_a_folder_that_cannot_be_hashed_removes_it(
    lab_url: str, tmp_path: Path
) -> None:
    class Odd(FolderQuantizer):
        def execute(self, recipe: Recipe, job: JobContext) -> Path:
            self.out.mkdir(parents=True, exist_ok=True)  # an empty folder
            return self.out

    plugin = Odd(tmp_path / "artifacts" / "odd")

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        with pytest.raises(DomainError) as err:
            await run_quantization(s, registry(plugin), tmp_path, OWNER, RECIPE, job)
        assert err.value.code == "artifact_empty"
        assert not plugin.out.exists()

    in_clean_session(lab_url, body)


def test_run_given_the_artifacts_dir_itself_and_a_failed_check_keeps_it(
    lab_url: str, tmp_path: Path
) -> None:
    class ReturnsTheWorkDir(FolderQuantizer):
        def execute(self, recipe: Recipe, job: JobContext) -> Path:
            (self.out / "keep.txt").parent.mkdir(parents=True, exist_ok=True)
            (self.out / "keep.txt").write_bytes(b"1")
            return self.out

    plugin = ReturnsTheWorkDir(tmp_path / "artifacts", verified=False)

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        with pytest.raises(DomainError):
            await run_quantization(s, registry(plugin), tmp_path, OWNER, RECIPE, job)
        assert (tmp_path / "artifacts" / "keep.txt").exists()

    in_clean_session(lab_url, body)


def test_run_given_a_registered_folder_and_a_failed_check_keeps_it(
    lab_url: str, tmp_path: Path
) -> None:
    out = tmp_path / "artifacts" / "out-fp8"
    good = FolderQuantizer(out)
    broken = FolderQuantizer(out, verified=False)

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        await run_quantization(s, registry(good), tmp_path, OWNER, RECIPE, job)
        with pytest.raises(DomainError):
            await run_quantization(s, registry(broken), tmp_path, OWNER, RECIPE, job)
        assert (out / "model.safetensors").exists()  # the registered folder stays
        assert await count(s) == 1

    in_clean_session(lab_url, body)


def test_run_given_two_concurrent_jobs_with_the_same_bytes_keeps_one_artifact(
    lab_url: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both jobs find no row, then both insert: the loser returns the winner's row."""
    outs = [tmp_path / "artifacts" / f"out-{n}.gguf" for n in (1, 2)]
    both_looked = asyncio.Barrier(2)

    def wait_after_first_lookup(s: AsyncSession) -> None:
        real = s.scalar
        calls = 0

        async def scalar(*args: Any, **kwargs: Any) -> Any:
            nonlocal calls
            result = await real(*args, **kwargs)
            calls += 1
            if calls == 1:  # the lookup of an existing artifact
                await both_looked.wait()
            return result

        monkeypatch.setattr(s, "scalar", scalar)

    async def go() -> None:
        maker = build_lab_sessionmaker(lab_url)
        async with maker() as s:
            await s.execute(text("TRUNCATE artifacts"))
            await s.commit()
        async with maker() as a, maker() as b:
            wait_after_first_lookup(a)
            wait_after_first_lookup(b)
            first, second = await asyncio.gather(
                *(
                    run_quantization(
                        s,
                        registry(FakeQuantizer(out)),
                        tmp_path,
                        OWNER,
                        RECIPE,
                        cast(JobContext, FakeJob()),
                    )
                    for s, out in ((a, outs[0]), (b, outs[1]))
                )
            )
        assert first.id == second.id
        async with maker() as s:
            assert await count(s) == 1
        kept = [out for out in outs if out.exists()]
        assert [f"artifacts/{out.name}" for out in kept] == [first.path]

    run(go())


def test_run_given_a_link_to_a_folder_inside_the_data_dir_refuses_it(
    lab_url: str, tmp_path: Path
) -> None:
    real = tmp_path / "artifacts" / "real"
    real.mkdir(parents=True)
    (real / "model.safetensors").write_bytes(CONTENT)
    link = tmp_path / "artifacts" / "link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks are not allowed on this machine")

    class ReturnsTheLink(FolderQuantizer):
        def execute(self, recipe: Recipe, job: JobContext) -> Path:
            return link

    async def body(s: AsyncSession) -> None:
        job = cast(JobContext, FakeJob())
        with pytest.raises(DomainError) as err:
            await run_quantization(
                s, registry(ReturnsTheLink(link)), tmp_path, OWNER, RECIPE, job
            )
        assert err.value.code == "artifact_unsafe"
        assert (real / "model.safetensors").exists()  # the target is left alone
        assert await count(s) == 0

    in_clean_session(lab_url, body)
