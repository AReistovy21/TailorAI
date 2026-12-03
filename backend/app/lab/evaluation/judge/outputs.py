"""The judgments log, the hashes that pin a judge run, and its measure records."""

import hashlib
import json
import os
import tempfile
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from app.core.errors import DomainError
from app.lab.artifacts.hashing import ArtifactDigest, hash_artifact
from app.lab.evaluation.judge.pairs import MAX_TOKENS, TEMPERATURE, JudgeTask, Judgment
from app.lab.evaluation.judge.rubric import RUBRIC_VERSION, prompt_hash
from app.lab.evaluation.judge.summary import (
    DEFAULT_RESAMPLES,
    DEFAULT_SEED,
    MAX_INVALID_RATE,
    JudgeSummary,
)
from app.lab.evaluation.results.records import MeasureRecord


def _line(j: Judgment) -> str:
    row = {
        "taskId": j.task_id,
        "order": j.order,
        "reply": j.reply,
        "originalScore": j.original_score,
        "quantizedScore": j.quantized_score,
    }
    # ASCII JSON: a lone surrogate in a reply still gives valid UTF-8.
    return json.dumps(row) + "\n"


def _log_exists() -> DomainError:
    return DomainError("log_exists", "A judgments log is already there.")


def write_log(path: Path, judgments: Sequence[Judgment]) -> ArtifactDigest:
    """Write one JSON line per judgment to a new file; never overwrites."""
    if not judgments:
        raise DomainError("log_empty", "There are no judgments to write.")
    if path.exists():
        raise _log_exists()
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".partial")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write("".join(_line(j) for j in judgments).encode("utf-8"))
        # A hard link fails if the target exists, even one made after the check.
        os.link(tmp, path)
    except FileExistsError as exc:
        raise _log_exists() from exc
    finally:
        os.unlink(tmp)
    return hash_artifact(path)


def _sha256_json(data: object) -> str:
    # ASCII JSON: lone surrogates are escaped, so the hash never crashes on them.
    text = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def config_hash(
    *,
    judge_model_id: str,
    judge_weights_sha256: str | None,
    judge_declared_version: str | None = None,
    baseline_ref: str,
    seed: int = DEFAULT_SEED,
    resamples: int = DEFAULT_RESAMPLES,
) -> str:
    """Everything that decides the verdicts: the judge, the baseline and the rubric.

    A judge behind an API has no weights: the version the API declares stands in.
    The key is added only when given, so a local judge's hash does not change.
    """
    if judge_weights_sha256 is None and judge_declared_version is None:
        raise DomainError(
            "judge_identity_missing", "The judge needs weights or a declared version."
        )
    version = (
        {}
        if judge_declared_version is None
        else {"declaredVersion": judge_declared_version}
    )
    return _sha256_json(
        {
            "judgeModelId": judge_model_id,
            "judgeWeightsSha256": judge_weights_sha256,
            **version,
            "baselineRef": baseline_ref,
            "promptHash": prompt_hash(),
            "rubricVersion": RUBRIC_VERSION,
            "temperature": TEMPERATURE,
            "maxTokens": MAX_TOKENS,
            "seed": seed,
            "resamples": resamples,
            "maxInvalidRate": MAX_INVALID_RATE,
        }
    )


def tasks_hash(tasks: Sequence[JudgeTask]) -> str:
    """Order-independent; any edit of any field changes it."""
    rows = sorted(
        json.dumps(
            [t.task_id, t.prompt, t.reference, t.original_answer, t.quantized_answer]
        )
        for t in tasks
    )
    return _sha256_json(rows)


def to_records(
    summary: JudgeSummary,
    *,
    model_id: str,
    quantization: str,
    dataset: str,
    config_hash: str,
    env_hash: str,
    catalog_hash: str,
    recorded_at: datetime,
) -> list[MeasureRecord]:
    """The summary as records of the quantized candidate, in a fixed order."""
    rows: list[tuple[str, float, str, tuple[float, float] | None]] = [
        ("judge_winrate", summary.winrate, "ratio", summary.winrate_ci),
        ("judge_score_delta", summary.score_delta, "points", summary.score_delta_ci),
    ]
    if summary.swap_agreement is not None:
        rows.append(("judge_swap_agreement", summary.swap_agreement, "ratio", None))
    rows.append(("judge_invalid_rate", summary.invalid_rate, "ratio", None))
    if summary.length_ratio is not None:
        rows.append(("judge_length_ratio", summary.length_ratio, "ratio", None))
    return [
        MeasureRecord(
            kpi_id=kpi_id,
            value=value,
            unit=unit,
            ci_low=ci[0] if ci else None,
            ci_high=ci[1] if ci else None,
            n=summary.tasks,
            source="judge",
            config_hash=config_hash,
            env_hash=env_hash,
            catalog_hash=catalog_hash,
            recorded_at=recorded_at,
            model_id=model_id,
            quantization=quantization,
            dataset=dataset,
        )
        for kpi_id, value, unit, ci in rows
    ]
