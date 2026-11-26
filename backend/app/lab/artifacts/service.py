"""Artifacts of one owner."""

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
