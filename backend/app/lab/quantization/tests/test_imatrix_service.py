"""P2.6b review: the production chain run_quantization -> plugin -> DbImatrixCache."""

# ruff: noqa: F811  # fixtures are imported, then used as parameters

import uuid
from pathlib import Path
from typing import cast

from app.core.jobs.runner import JobContext
from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.gguf.plugin import GgufQuantizer
from app.lab.quantization.gguf.tests.test_imatrix_reuse import (
    RecordingJob,
    imatrix_runs,
)
from app.lab.quantization.gguf.tests.test_plugin import (  # noqa: F401  # fixtures
    TOOLS,
    FakeRunner,
    source,
)
from app.lab.quantization.imatrix import DbImatrixCache
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.service import run_quantization
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401  # fixture
    lab_url,
)
from app.lab.recipes.schema import Recipe
from conftest import run


def test_run_quantization_reuses_the_imatrix_through_the_database_cache(
    tmp_path: Path, source: Path, lab_url: str
) -> None:
    maker = build_lab_sessionmaker(lab_url)
    runner = FakeRunner()
    registry = PluginRegistry()
    registry.register(
        GgufQuantizer(
            TOOLS,
            runner,
            tmp_path / "artifacts",
            resolve_source=lambda model: source,
            resolve_dataset=lambda name: source / "calibration.txt",
            cache=DbImatrixCache(maker, tmp_path),
        )
    )
    model = f"org/{uuid.uuid4().hex}"  # a fresh key in the shared test database

    async def quantize(fmt: str) -> None:
        recipe = Recipe(
            source_model=model, method="gguf", format=fmt, calibration_dataset="d"
        )
        job = cast(JobContext, RecordingJob())
        async with maker() as session:
            await run_quantization(
                session, registry, tmp_path, uuid.uuid4(), recipe, job
            )

    run(quantize("Q4_K_M"))
    run(quantize("IQ4_XS"))
    assert imatrix_runs(runner) == 1
