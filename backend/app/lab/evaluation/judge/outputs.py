"""The judgments log, the hashes that pin a judge run, and its measure records."""

import hashlib
import json
import os
import re
import tempfile
import uuid
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import BinaryIO, Self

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


class JudgmentLog:
    """A new log file filled one judgment at a time; lines are kept on failure."""

    def __init__(self, path: Path) -> None:
        self._path = path
        try:
            self._file: BinaryIO = path.open("xb")
        except FileExistsError as exc:
            raise _log_exists() from exc
        self._count = 0

    def append(self, judgment: Judgment) -> None:
        self._file.write(_line(judgment).encode("ascii"))
        self._file.flush()
        self._count += 1

    def close(self) -> ArtifactDigest:
        self._file.close()
        if not self._count:
            self._path.unlink(missing_ok=True)
            raise DomainError("log_empty", "There are no judgments to write.")
        return hash_artifact(self._path)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self._file.close()
        if not self._count:
            self._path.unlink(missing_ok=True)


def judge_log_path(data_dir: Path, owner_id: uuid.UUID) -> Path:
    """A fresh path under the owner's folder; no user input reaches it."""
    folder = data_dir / "judge" / str(owner_id)
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f"{uuid.uuid4()}.jsonl"


def _family(model_id: str) -> str:
    # shortcut: leading letters of the name only (Meta-Llama and Llama differ),
    # use a table of families when it matters.
    match = re.match(r"[a-z]+", model_id.rsplit("/", 1)[-1].lower())
    return match.group() if match else ""


def judge_warnings(judge_model_id: str, candidate_model_id: str) -> tuple[str, ...]:
    family = _family(judge_model_id)
    if family and family == _family(candidate_model_id):
        return ("judge_same_family",)
    return ()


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
    if not judge_weights_sha256 and not judge_declared_version:
        raise DomainError(
            "judge_identity_missing", "The judge needs weights or a declared version."
        )
    version = (
        {}
        if not judge_declared_version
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
