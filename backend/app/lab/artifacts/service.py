"""Artifacts of one owner."""

from collections.abc import Collection
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.lab.artifacts.models import Artifact


async def list_artifacts(
    session: AsyncSession, owner_id: UUID, limit: int, offset: int
) -> tuple[list[Artifact], int]:
    """The owner's artifacts, newest first, and how many there are in all."""
    total = await session.scalar(
        select(func.count()).select_from(Artifact).where(Artifact.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(Artifact)
        .where(Artifact.owner_id == owner_id)
        .order_by(Artifact.created_at.desc(), Artifact.id)
        .limit(limit)
        .offset(offset)
    )
    return list(rows), total or 0


async def latest_by_recipe_hash(
    session: AsyncSession, owner_id: UUID, hashes: Collection[str]
) -> dict[str, UUID]:
    """The id of the owner's newest artifact for each recipe hash."""
    rows = await session.execute(
        select(Artifact.recipe_hash, Artifact.id)
        .where(Artifact.owner_id == owner_id, Artifact.recipe_hash.in_(hashes))
        .order_by(Artifact.created_at, Artifact.id)
    )
    return {h: i for h, i in rows}  # oldest first, so the newest row wins
