"""Layer contribution analysis: validation, job, persistence and listing."""

import asyncio
import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.jobs.runner import JobContext, JobFailure, JobHandler
from app.lab.artifacts.models import Artifact
from app.lab.quantization.calibration.models import CalibrationSet
from app.lab.quantization.datasets import resolve_dataset_file
from app.lab.quantization.layers.models import LayerAnalysis
from app.lab.quantization.layers.schemas import (
    LayerAnalysisCreate,
    LayerAnalysisList,
    LayerAnalysisRead,
)
from app.lab.quantization.layers.source import HiddenStateSource

KIND = "layer_analysis"
METHOD = "block-hooks-v1"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalysisInputs:
    """Validated local paths and hashes resolved before queuing or running a job."""

    artifact_id: UUID
    artifact_path: Path
    artifact_sha256: str
    calibration_set_id: UUID
    calibration_path: Path
    calibration_sha256: str


def _config_hash(artifact_sha256: str, calibration_sha256: str, max_tokens: int) -> str:
    payload = json.dumps(
        {
            "artifact_sha256": artifact_sha256,
            "calibration_sha256": calibration_sha256,
            "max_tokens": max_tokens,
            "method": METHOD,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


async def validate_analysis_request(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    artifact_id: UUID,
    calibration_set_id: UUID,
) -> AnalysisInputs:
    """Verify the caller owns both resources and that the artifact is a folder."""
    artifact = await session.scalar(
        select(Artifact).where(
            Artifact.id == artifact_id, Artifact.owner_id == owner_id
        )
    )
    if artifact is None:
        raise NotFoundError("artifact_not_found", "The artifact does not exist.")
    if not artifact.is_folder:
        raise ConflictError(
            "analysis_unsupported",
            "Layer analysis requires a model folder artifact.",
        )

    root = data_dir.resolve()
    raw_artifact = data_dir / artifact.path
    if raw_artifact.is_symlink() or raw_artifact.is_junction():
        raise ConflictError(
            "analysis_unsupported",
            "The artifact folder path is not supported.",
        )
    artifact_path = raw_artifact.resolve()
    if not artifact_path.is_relative_to(root) or not artifact_path.is_dir():
        raise ConflictError(
            "analysis_unsupported",
            "The artifact folder is missing or invalid.",
        )

    cal_set = await session.scalar(
        select(CalibrationSet).where(
            CalibrationSet.id == calibration_set_id,
            CalibrationSet.owner_id == owner_id,
        )
    )
    if cal_set is None:
        raise NotFoundError(
            "calibration_set_not_found", "The calibration set does not exist."
        )
    try:
        cal_path = resolve_dataset_file(data_dir, cal_set.name)
    except NotFoundError:
        raise NotFoundError(
            "calibration_set_not_found", "The calibration set file is missing."
        ) from None

    return AnalysisInputs(
        artifact_id=artifact.id,
        artifact_path=artifact_path,
        artifact_sha256=artifact.sha256,
        calibration_set_id=cal_set.id,
        calibration_path=cal_path,
        calibration_sha256=cal_set.sha256,
    )


async def check_analysis_request(
    session: AsyncSession,
    source: HiddenStateSource,
    data_dir: Path,
    owner_id: UUID,
    data: LayerAnalysisCreate,
) -> None:
    """Validate ownership and paths, then that the weights fit free memory (409)."""
    inputs = await validate_analysis_request(
        session, data_dir, owner_id, data.artifact_id, data.calibration_set_id
    )
    await asyncio.to_thread(source.ensure_fits, inputs.artifact_path)


async def run_layer_analysis(
    session: AsyncSession,
    source: HiddenStateSource,
    data_dir: Path,
    owner_id: UUID,
    data: LayerAnalysisCreate,
    job: JobContext,
) -> LayerAnalysisRead:
    """Execute layer analysis using `source` and persist the result in Lab DB."""
    inputs = await validate_analysis_request(
        session, data_dir, owner_id, data.artifact_id, data.calibration_set_id
    )
    calibration_text = inputs.calibration_path.read_text(encoding="utf-8")
    result = await asyncio.to_thread(
        source.collect,
        inputs.artifact_path,
        calibration_text,
        data.max_tokens,
        job,
    )
    if not result.layers:
        raise DomainError("analysis_failed", "Model produced no layer contributions.")

    row = LayerAnalysis(
        owner_id=owner_id,
        artifact_id=inputs.artifact_id,
        calibration_set_id=inputs.calibration_set_id,
        tokens=result.tokens,
        layers=[item.model_dump() for item in result.layers],
        config_hash=_config_hash(
            inputs.artifact_sha256, inputs.calibration_sha256, data.max_tokens
        ),
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return LayerAnalysisRead.model_validate(row)


async def list_analyses(
    session: AsyncSession, owner_id: UUID, limit: int, offset: int
) -> LayerAnalysisList:
    """The caller's layer analyses, newest first."""
    total = await session.scalar(
        select(func.count())
        .select_from(LayerAnalysis)
        .where(LayerAnalysis.owner_id == owner_id)
    )
    rows = await session.scalars(
        select(LayerAnalysis)
        .where(LayerAnalysis.owner_id == owner_id)
        .order_by(LayerAnalysis.created_at.desc(), LayerAnalysis.id)
        .limit(limit)
        .offset(offset)
    )
    return LayerAnalysisList(
        items=[LayerAnalysisRead.model_validate(r) for r in rows],
        total=total or 0,
    )


async def get_analysis(
    session: AsyncSession, owner_id: UUID, analysis_id: UUID
) -> LayerAnalysisRead:
    """One layer analysis owned by `owner_id`, or 404."""
    row = await session.scalar(
        select(LayerAnalysis).where(
            LayerAnalysis.id == analysis_id,
            LayerAnalysis.owner_id == owner_id,
        )
    )
    if row is None:
        raise NotFoundError("analysis_not_found", "Layer analysis not found.")
    return LayerAnalysisRead.model_validate(row)


def layer_analysis_handler(
    maker: async_sessionmaker[AsyncSession],
    source: HiddenStateSource,
    data_dir: Path,
    owner_id: UUID,
    data: LayerAnalysisCreate,
) -> JobHandler:
    """Build a synchronous job handler that runs layer analysis in its own loop."""

    async def _run(ctx: JobContext) -> None:
        async with maker() as session:
            await run_layer_analysis(session, source, data_dir, owner_id, data, ctx)

    def handler(ctx: JobContext) -> None:
        try:
            asyncio.run(_run(ctx))
        except DomainError as error:
            raise JobFailure(error.code, error.message) from None
        except Exception:
            logger.exception("Layer analysis job failed")
            raise JobFailure(
                "layer_analysis_failed", "The layer analysis failed."
            ) from None

    return handler
