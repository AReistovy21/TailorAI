"""Run a quantizer plugin and register the artifact it produced."""

import asyncio
import hashlib
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.artifacts.models import Artifact
from app.lab.quantization.registry import PluginRegistry
from app.lab.recipes.schema import Recipe

_CHUNK = 1024 * 1024


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


async def run_quantization(
    session: AsyncSession,
    registry: PluginRegistry,
    data_dir: Path,
    owner_id: UUID,
    recipe: Recipe,
    job: JobContext,
) -> Artifact:
    plugin = registry.for_recipe(recipe)
    # In a thread: the plugin and job.log are blocking and start their own event loop.
    path = (await asyncio.to_thread(plugin.execute, recipe, job)).resolve()
    root = data_dir.resolve()
    if not path.is_relative_to(root):
        raise DomainError(
            "artifact_outside_data_dir", "The artifact is outside the data directory."
        )
    if not plugin.verify(path):
        raise DomainError(
            "artifact_verification_failed", "The artifact did not pass verification."
        )
    sha256 = _sha256(path)
    existing = await session.scalar(
        select(Artifact).where(Artifact.owner_id == owner_id, Artifact.sha256 == sha256)
    )
    if existing is not None:
        return existing
    artifact = Artifact(
        owner_id=owner_id,
        source_model=recipe.source_model,
        method=recipe.method,
        format=recipe.format,
        recipe_hash=recipe.hash(),
        path=path.relative_to(root).as_posix(),
        size_bytes=path.stat().st_size,
        sha256=sha256,
    )
    session.add(artifact)
    await session.commit()
    return artifact
