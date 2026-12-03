"""Compare the stored records of two (model, quantization) on one dataset."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import DomainError
from app.lab.evaluation.results.records import MeasureRecord
from app.lab.evaluation.results.service import query_for_owner


@dataclass(frozen=True)
class Target:
    model_id: str
    quantization: str
    artifact_sha256: str  # records of another artifact of the same format never match


@dataclass(frozen=True)
class KpiDelta:
    kpi_id: str
    unit: str
    left: float
    right: float
    difference: float
    relative: float | None
    intervals_overlap: bool | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class RecordComparison:
    deltas: tuple[KpiDelta, ...]
    only_left: tuple[str, ...]
    only_right: tuple[str, ...]


def _latest(records: Sequence[MeasureRecord]) -> dict[str, MeasureRecord]:
    latest: dict[str, MeasureRecord] = {}
    for rec in records:
        kept = latest.get(rec.kpi_id)
        if kept is None or rec.recorded_at > kept.recorded_at:
            latest[rec.kpi_id] = rec
    return latest


def _overlap(a: MeasureRecord, b: MeasureRecord) -> bool | None:
    if a.ci_low is None or a.ci_high is None or b.ci_low is None or b.ci_high is None:
        return None
    return a.ci_low <= b.ci_high and b.ci_low <= a.ci_high


def _unpinned(rec: MeasureRecord) -> bool:
    return rec.source == "lm-eval" and rec.dataset_revision in (None, "unpinned")


def _delta(a: MeasureRecord, b: MeasureRecord) -> KpiDelta:
    if a.catalog_hash != b.catalog_hash:
        raise DomainError(
            "catalog_mismatch", f"KPI {a.kpi_id} was measured with another catalog"
        )
    if a.unit != b.unit:
        raise DomainError("unit_mismatch", f"KPI {a.kpi_id} has two different units")
    difference = b.value - a.value
    warnings = tuple(
        code
        for code, differs in (
            ("config_hash_differs", a.config_hash != b.config_hash),
            ("env_hash_differs", a.env_hash != b.env_hash),
            ("limit_mismatch", a.n != b.n),
            ("dataset_unpinned", _unpinned(a) or _unpinned(b)),
        )
        if differs
    )
    return KpiDelta(
        kpi_id=a.kpi_id,
        unit=a.unit,
        left=a.value,
        right=b.value,
        difference=difference,
        relative=None if a.value == 0 else difference / a.value,
        intervals_overlap=_overlap(a, b),
        warnings=warnings,
    )


def compare_records(
    left: Sequence[MeasureRecord], right: Sequence[MeasureRecord]
) -> RecordComparison:
    """A delta per KPI found on both sides, right minus left."""
    if not left or not right:
        raise DomainError("no_records", "A side of the comparison has no records")
    if {r.dataset for r in left} != {r.dataset for r in right}:
        raise DomainError("dataset_mismatch", "The two sides use different datasets")
    a, b = _latest(left), _latest(right)
    return RecordComparison(
        deltas=tuple(_delta(a[k], b[k]) for k in sorted(a.keys() & b.keys())),
        only_left=tuple(sorted(a.keys() - b.keys())),
        only_right=tuple(sorted(b.keys() - a.keys())),
    )


async def compare_targets(
    session: AsyncSession,
    owner_id: uuid.UUID,
    data_dir: Path,
    left: Target,
    right: Target,
    dataset: str,
) -> RecordComparison:
    """Compare what the owner stored for two targets on one dataset."""
    sides = [
        await query_for_owner(
            session,
            owner_id,
            data_dir,
            model_id=t.model_id,
            quantization=t.quantization,
            dataset=dataset,
            artifact_sha256=t.artifact_sha256,
        )
        for t in (left, right)
    ]
    return compare_records(sides[0], sides[1])
