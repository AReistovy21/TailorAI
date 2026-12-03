"""Calibration sets: domain text mixed with general text, saved as a dataset."""

import random
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.lab.quantization.calibration.models import CalibrationSet
from app.lab.quantization.calibration.schemas import (
    PROFILES,
    CalibrationSetList,
    CalibrationSetRead,
)
from app.lab.quantization.datasets import dataset_hash

__all__ = ["PROFILES", "create_set", "list_sets", "mix"]

TOTAL_LINES = 400


def mix(
    domain: list[str], general: list[str], share: float, seed: int, total: int
) -> str:
    """`total` lines, `round(total * share)` from `domain` and the rest from `general`.

    Deterministic for a given seed; lines repeat when a source has fewer than needed.
    """
    rng = random.Random(seed)
    n_domain = round(total * share)
    lines = rng.choices(domain, k=n_domain) + rng.choices(general, k=total - n_domain)
    rng.shuffle(lines)
    return "\n".join(lines) + "\n"


async def create_set(
    session: AsyncSession,
    data_dir: Path,
    owner_id: uuid.UUID,
    profile: str,
    domain_share: float,
) -> CalibrationSetRead:
    entry = PROFILES[profile]
    set_id = uuid.uuid4()
    name = f"calibration-{profile}-{set_id.hex[:12]}"
    text = mix(
        entry.domain_file.read_text("utf-8").splitlines(),
        entry.general_file.read_text("utf-8").splitlines(),
        domain_share,
        set_id.int,
        TOTAL_LINES,
    )
    folder = data_dir / "datasets"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.txt"
    path.write_text(text, "utf-8", newline="\n")
    row = CalibrationSet(
        id=set_id,
        owner_id=owner_id,
        profile=profile,
        name=name,
        sha256=dataset_hash(path),
        domain_share=domain_share,
    )
    session.add(row)
    try:
        await session.commit()
    except Exception:
        path.unlink(missing_ok=True)
        raise
    await session.refresh(row)
    return CalibrationSetRead.model_validate(row)


async def list_sets(
    session: AsyncSession, owner_id: uuid.UUID, limit: int, offset: int
) -> CalibrationSetList:
    """The owner's sets, newest first."""
    total = await session.scalar(
        select(func.count())
        .select_from(CalibrationSet)
        .where(CalibrationSet.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(CalibrationSet)
        .where(CalibrationSet.owner_id == owner_id)
        .order_by(CalibrationSet.created_at.desc(), CalibrationSet.id)
        .limit(limit)
        .offset(offset)
    )
    return CalibrationSetList(
        items=[CalibrationSetRead.model_validate(r) for r in rows], total=total or 0
    )
