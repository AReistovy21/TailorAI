"""Run a quantizer plugin and register the artifact it produced."""

import asyncio
import shutil
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.artifacts.hashing import hash_artifact
from app.lab.artifacts.models import Artifact
from app.lab.quantization.registry import PluginRegistry
from app.lab.recipes.schema import Recipe


async def _discard(session: AsyncSession, root: Path, path: Path) -> None:
    """Remove an output that will not be registered, so it is not left orphaned.

    Only a path inside `<data dir>/artifacts` that no artifact row points to: never the
    folder itself, the data dir, or something already registered.
    """
    work = root / "artifacts"
    if path == work or not path.is_relative_to(work):
        return
    registered = await session.scalar(
        select(Artifact.id).where(Artifact.path == path.relative_to(root).as_posix())
    )
    if registered is not None:
        return
    if path.is_dir():
        shutil.rmtree(path, ignore_errors=True)
    else:
        path.unlink(missing_ok=True)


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
    produced = await asyncio.to_thread(plugin.execute, recipe, job)
    return await register_artifact(
        session, data_dir, owner_id, recipe, produced, plugin.verify
    )


async def register_artifact(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    recipe: Recipe,
    produced: Path,
    verify: Callable[[Path], bool],
) -> Artifact:
    """Check a produced output, hash it and store (or reuse) its artifact row."""
    if produced.is_symlink() or produced.is_junction():  # before resolve() follows it
        raise DomainError("artifact_unsafe", "The artifact path is a link.")
    path = produced.resolve()
    root = data_dir.resolve()
    if not path.is_relative_to(root):
        raise DomainError(
            "artifact_outside_data_dir", "The artifact is outside the data directory."
        )
    if not verify(path):
        await _discard(session, root, path)
        raise DomainError(
            "artifact_verification_failed", "The artifact did not pass verification."
        )
    try:
        digest = hash_artifact(path)
    except DomainError:
        await _discard(session, root, path)
        raise
    rel = path.relative_to(root).as_posix()
    existing = await _find(session, owner_id, digest.sha256)
    if existing is None:
        artifact = Artifact(
            owner_id=owner_id,
            source_model=recipe.source_model,
            method=recipe.method,
            format=recipe.format,
            recipe_hash=recipe.hash(),
            path=rel,
            size_bytes=digest.size_bytes,
            sha256=digest.sha256,
            is_folder=digest.is_folder,
        )
        session.add(artifact)
        try:
            await session.commit()
            return artifact
        except IntegrityError:  # another job registered the same bytes meanwhile
            await session.rollback()
            existing = await _find(session, owner_id, digest.sha256)
            if existing is None:
                raise
    if existing.path != rel:
        await _discard(session, root, path)  # a duplicate copy nobody points to
    return existing


async def _find(session: AsyncSession, owner_id: UUID, sha256: str) -> Artifact | None:
    return await session.scalar(
        select(Artifact).where(Artifact.owner_id == owner_id, Artifact.sha256 == sha256)
    )
