"""Layer contribution analysis: cosine math, transformers adapter, and service."""

import asyncio
import hashlib
import inspect
import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID

import numpy as np
from numpy.typing import NDArray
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
    LayerContribution,
)

KIND = "layer_analysis"
DEFAULT_MAX_TOKENS = 512
_WINDOW_CAP = 512

type FloatArray = NDArray[np.float64]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LayerTrace:
    """Hidden states and optional MoE router logits from one forward run."""

    tokens: int
    hidden_states: tuple[FloatArray, ...]
    router_logits: tuple[FloatArray | None, ...] | None = None
    top_k: int = 1


class HiddenStateSource(Protocol):
    """Runs a model folder on calibration text and returns per-layer hidden states."""

    def collect(
        self,
        model_dir: Path,
        calibration_text: str,
        max_tokens: int | None,
        job: JobContext,
    ) -> LayerTrace: ...


@dataclass(frozen=True)
class AnalysisInputs:
    """Validated local paths and hashes resolved before queuing or running a job."""

    artifact_id: UUID
    artifact_path: Path
    artifact_sha256: str
    calibration_set_id: UUID
    calibration_path: Path
    calibration_sha256: str


def layer_contribution(inputs: FloatArray, outputs: FloatArray) -> float:
    """1 minus mean cosine similarity between input and output hidden states."""
    x = np.asarray(inputs, dtype=np.float64)
    y = np.asarray(outputs, dtype=np.float64)
    if x.shape != y.shape:
        raise ValueError(f"Hidden state shapes differ: {x.shape} vs {y.shape}")
    if x.ndim < 2 or x.shape[-1] == 0:
        raise ValueError("Hidden states must have shape (..., hidden_dim)")
    dim = x.shape[-1]
    x2 = x.reshape(-1, dim)
    y2 = y.reshape(-1, dim)
    if x2.shape[0] == 0:
        raise ValueError("Hidden states contain no tokens")

    dots = np.sum(x2 * y2, axis=-1)
    norm_x = np.linalg.norm(x2, axis=-1)
    norm_y = np.linalg.norm(y2, axis=-1)
    denom = norm_x * norm_y

    both_zero = (norm_x == 0.0) & (norm_y == 0.0)
    cos = np.zeros_like(denom, dtype=np.float64)
    nonzero = denom > 0.0
    cos[nonzero] = np.clip(dots[nonzero] / denom[nonzero], -1.0, 1.0)
    cos[both_zero] = 1.0
    return float(1.0 - np.mean(cos))


def expert_frequency(logits: FloatArray, top_k: int = 1) -> list[float]:
    """Share of routing selections assigned to each expert across tokens."""
    arr = np.asarray(logits, dtype=np.float64)
    if arr.ndim < 2 or arr.shape[-1] == 0:
        return []
    n_experts = arr.shape[-1]
    flat = arr.reshape(-1, n_experts)
    n_tokens = flat.shape[0]
    if n_tokens == 0:
        return []
    k = max(1, min(top_k, n_experts))
    # Sort descending per token and take the top-k expert indices.
    top_indices = np.argsort(-flat, axis=-1)[:, :k]
    counts = np.bincount(top_indices.reshape(-1), minlength=n_experts)
    total = float(n_tokens * k)
    return [float(c) / total for c in counts]


def compute_layer_contributions(
    hidden_states: Sequence[FloatArray],
    router_logits: Sequence[FloatArray | None] | None = None,
    top_k: int = 1,
) -> list[LayerContribution]:
    """Compute per-layer contribution and optional MoE expert routing frequency."""
    if len(hidden_states) < 2:
        return []
    results: list[LayerContribution] = []
    for idx in range(len(hidden_states) - 1):
        contrib = layer_contribution(hidden_states[idx], hidden_states[idx + 1])
        freq: list[float] | None = None
        if (
            router_logits is not None
            and idx < len(router_logits)
            and router_logits[idx] is not None
        ):
            layer_router = router_logits[idx]
            if layer_router is not None:
                freq = expert_frequency(layer_router, top_k=top_k)
        results.append(
            LayerContribution(
                layer=idx,
                contribution=contrib,
                expert_frequency=freq,
            )
        )
    return results


def _config_hash(
    artifact_sha256: str, calibration_sha256: str, max_tokens: int | None
) -> str:
    payload = json.dumps(
        {
            "artifact_sha256": artifact_sha256,
            "calibration_sha256": calibration_sha256,
            "max_tokens": max_tokens,
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class TransformersHiddenStateSource:
    """Loads a local transformers folder artifact and collects hidden states."""

    def collect(
        self,
        model_dir: Path,
        calibration_text: str,
        max_tokens: int | None,
        job: JobContext,
    ) -> LayerTrace:
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError:
            raise DomainError(
                "transformers_unavailable",
                "PyTorch and transformers are required for layer analysis.",
            ) from None

        job.log("Loading tokenizer and model")
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
        model = AutoModelForCausalLM.from_pretrained(
            str(model_dir), local_files_only=True
        )
        model.eval()  # type: ignore[no-untyped-call]  # untyped in transformers stub

        token_limit = max_tokens if max_tokens is not None else DEFAULT_MAX_TOKENS
        encoded = tokenizer(
            calibration_text,
            return_tensors="pt",
            add_special_tokens=False,
        )
        input_ids = encoded["input_ids"]
        if input_ids.ndim == 2:
            input_ids = input_ids[0]
        input_ids = input_ids[:token_limit]
        total_tokens = int(input_ids.numel())
        if total_tokens == 0:
            raise DomainError(
                "calibration_empty",
                "The calibration set produced zero tokens.",
            )

        max_pos = int(getattr(model.config, "max_position_embeddings", _WINDOW_CAP))
        window = max(1, min(max_pos, _WINDOW_CAP))
        supports_router = (
            "output_router_logits" in inspect.signature(model.forward).parameters
        )
        top_k = int(getattr(model.config, "num_experts_per_tok", 1) or 1)

        hidden_chunks: list[list[FloatArray]] | None = None
        router_chunks: list[list[FloatArray] | None] | None = None
        offsets = list(range(0, total_tokens, window))

        with torch.no_grad():
            for step, start in enumerate(offsets, start=1):
                if job.is_cancelled():
                    raise DomainError("job_cancelled", "The job was cancelled.")
                chunk = input_ids[start : start + window].unsqueeze(0)
                kwargs: dict[str, object] = {
                    "input_ids": chunk,
                    "output_hidden_states": True,
                }
                if supports_router:
                    kwargs["output_router_logits"] = True
                outputs = model(**kwargs)
                states = outputs.hidden_states
                if states is None or len(states) < 2:
                    raise DomainError(
                        "analysis_failed",
                        "Model did not return hidden states.",
                    )
                if hidden_chunks is None:
                    hidden_chunks = [[] for _ in range(len(states))]
                for i, tensor in enumerate(states):
                    arr = np.asarray(
                        tensor.detach().to(torch.float64).cpu().numpy(),
                        dtype=np.float64,
                    )
                    hidden_chunks[i].append(arr.reshape(-1, arr.shape[-1]))

                raw_router = getattr(outputs, "router_logits", None)
                if raw_router is not None:
                    if router_chunks is None:
                        router_chunks = [
                            [] if item is not None else None for item in raw_router
                        ]
                    for i, r_tensor in enumerate(raw_router):
                        bucket = router_chunks[i]
                        if r_tensor is not None and bucket is not None:
                            r_arr = np.asarray(
                                r_tensor.detach().to(torch.float64).cpu().numpy(),
                                dtype=np.float64,
                            )
                            bucket.append(r_arr.reshape(-1, r_arr.shape[-1]))

                done = min(start + window, total_tokens)
                job.set_progress(
                    int(step * 90 / len(offsets)),
                    f"Processed {done}/{total_tokens} tokens",
                )

        assert hidden_chunks is not None
        merged_hidden = tuple(np.concatenate(parts, axis=0) for parts in hidden_chunks)
        merged_router: tuple[FloatArray | None, ...] | None = None
        if router_chunks is not None:
            merged_router = tuple(
                np.concatenate(parts, axis=0) if parts else None
                for parts in router_chunks
            )
        return LayerTrace(
            tokens=total_tokens,
            hidden_states=merged_hidden,
            router_logits=merged_router,
            top_k=top_k,
        )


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
    trace = await asyncio.to_thread(
        source.collect,
        inputs.artifact_path,
        calibration_text,
        data.max_tokens,
        job,
    )
    layers = compute_layer_contributions(
        trace.hidden_states,
        router_logits=trace.router_logits,
        top_k=trace.top_k,
    )
    if not layers:
        raise DomainError("analysis_failed", "Model produced no layer contributions.")

    row = LayerAnalysis(
        owner_id=owner_id,
        artifact_id=inputs.artifact_id,
        calibration_set_id=inputs.calibration_set_id,
        tokens=trace.tokens,
        layers=[item.model_dump() for item in layers],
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
