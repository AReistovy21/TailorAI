"""Plugin registry, source folders and the job handler of a quantization."""

import asyncio
import logging
import shutil
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import DomainError, NotFoundError, UnprocessableError
from app.core.jobs.runner import JobContext, JobFailure, JobHandler
from app.core.settings import Settings
from app.db.lab import build_lab_sessionmaker
from app.lab.downloads.paths import UnsafePathError, safe_folder
from app.lab.engines.capabilities import EngineCapabilities
from app.lab.engines.registry import EngineRegistry
from app.lab.quantization.datasets import resolve_dataset_file
from app.lab.quantization.fp8.plugin import build_fp8_plugin
from app.lab.quantization.gguf.plugin import build_gguf_plugin
from app.lab.quantization.imatrix import DbImatrixCache
from app.lab.quantization.llmc.plugin import build_llmc_plugins
from app.lab.quantization.registry import PluginRegistry
from app.lab.quantization.service import run_quantization
from app.lab.recipes.schema import Recipe

KIND = "quantization"

logger = logging.getLogger(__name__)


def resolve_source(data_dir: Path, model_id: str) -> Path:
    """The downloaded folder of `model_id`, never outside `<data dir>/models`."""
    try:
        folder = safe_folder(data_dir / "models", model_id)
    except UnsafePathError:
        raise UnprocessableError(
            "unsafe_model_id", "The model id is not valid."
        ) from None
    if not folder.is_dir():
        raise NotFoundError(
            "source_not_downloaded", f"The model {model_id} is not downloaded."
        )
    return folder


def remove_stale_partials(work_dir: Path) -> None:
    """Delete the `*.partial` staging folders a killed run left in `work_dir`."""
    for path in work_dir.glob("*.partial"):
        if path.is_dir() and not path.is_symlink() and not path.is_junction():
            shutil.rmtree(path, ignore_errors=True)


def build_quantizers(settings: Settings) -> PluginRegistry:
    registry = PluginRegistry()
    data_dir = settings.lab_data_dir
    # at app start no job runs yet, so every staging folder is from a dead process
    remove_stale_partials(data_dir / "artifacts")
    cache = None
    if settings.lab_database_url:
        cache = DbImatrixCache(
            build_lab_sessionmaker(settings.lab_database_url), data_dir
        )
    plugin = build_gguf_plugin(
        settings.llama_cpp_dir,
        work_dir=data_dir / "artifacts",
        resolve_source=lambda model_id: resolve_source(data_dir, model_id),
        resolve_dataset=lambda name: resolve_dataset_file(data_dir, name),
        python=settings.llama_convert_python,
        cache=cache,
    )
    if plugin is not None:
        registry.register(plugin)
    fp8 = build_fp8_plugin(
        work_dir=data_dir / "artifacts",
        resolve_source=lambda model_id: resolve_source(data_dir, model_id),
    )
    if fp8 is not None:
        registry.register(fp8)
    for autoround in build_llmc_plugins(
        work_dir=data_dir / "artifacts",
        resolve_source=lambda model_id: resolve_source(data_dir, model_id),
        resolve_dataset=lambda name: resolve_dataset_file(data_dir, name),
    ):
        registry.register(autoround)
    return registry


def engine_capabilities(registry: EngineRegistry, engine: str) -> EngineCapabilities:
    specs = [spec for spec in registry.specs() if spec.name == engine]
    if not specs:
        raise NotFoundError("engine_not_found", f"Unknown engine {engine}.")
    return specs[-1].capabilities  # specs() is sorted by version: the last is newest


def parse_gpu_arch(value: str | None) -> tuple[int, int] | None:
    if not value:
        return None
    major, minor = value.split(".")
    return int(major), int(minor)


def quantization_handler(
    maker: async_sessionmaker[AsyncSession],
    plugins: PluginRegistry,
    data_dir: Path,
    owner_id: UUID,
    recipe: Recipe,
) -> JobHandler:
    async def run(ctx: JobContext) -> None:
        async with maker() as session:
            await run_quantization(session, plugins, data_dir, owner_id, recipe, ctx)

    def handler(ctx: JobContext) -> None:
        try:
            asyncio.run(run(ctx))
        except DomainError as error:
            raise JobFailure(error.code, error.message) from None
        except Exception:  # the text may hold paths or tool output: log only
            logger.exception("Quantization job failed")
            raise JobFailure(
                "quantization_failed", "The quantization failed."
            ) from None

    return handler
