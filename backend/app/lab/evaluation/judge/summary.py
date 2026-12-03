"""From judgments to win-rate, score delta and their bootstrap intervals."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from app.core.errors import DomainError
from app.lab.evaluation.judge.pairs import JudgeTask, Judgment, check_unique_ids

MAX_INVALID_RATE = 0.05
DEFAULT_SEED = 0
DEFAULT_RESAMPLES = 2000


@dataclass(frozen=True)
class JudgeSummary:
    tasks: int
    winrate: float
    winrate_ci: tuple[float, float]
    score_delta: float
    score_delta_ci: tuple[float, float]
    # None when no task has both orders valid.
    swap_agreement: float | None
    invalid_rate: float
    # None when the original answers have no characters at all.
    length_ratio: float | None


def _sign(value: float) -> int:
    return (value > 0) - (value < 0)


def _check_invalid(judgments: Sequence[Judgment]) -> float:
    invalid = sum(j.original_score is None for j in judgments)
    if invalid == len(judgments):
        raise DomainError("judge_no_valid", "The judge gave no valid reply.")
    rate = invalid / len(judgments)
    if rate > MAX_INVALID_RATE:
        raise DomainError(
            "judge_too_many_invalid", "Too many judge replies were invalid."
        )
    return rate


def _diffs_by_task(judgments: Sequence[Judgment]) -> dict[str, dict[str, int]]:
    """Per task, per order: quantized score minus original score (valid only)."""
    diffs: dict[str, dict[str, int]] = {}
    for j in judgments:
        if j.original_score is None or j.quantized_score is None:
            continue
        diffs.setdefault(j.task_id, {})[j.order] = j.quantized_score - j.original_score
    return diffs


def _interval(
    values: npt.NDArray[np.float64], picks: npt.NDArray[np.int64], point: float
) -> tuple[float, float]:
    """Percentile bootstrap, widened to hold `point` (a record requires it)."""
    low, high = np.percentile(values[picks].mean(axis=1), [2.5, 97.5])
    return min(float(low), point), max(float(high), point)


def _length_ratio(tasks: Sequence[JudgeTask]) -> float | None:
    original = sum(len(t.original_answer) for t in tasks)
    if original == 0:
        return None
    return sum(len(t.quantized_answer) for t in tasks) / original


def _check_known(tasks: Sequence[JudgeTask], judgments: Sequence[Judgment]) -> None:
    known = {t.task_id for t in tasks}
    if any(j.task_id not in known for j in judgments):
        raise DomainError(
            "judgment_unknown_task", "A judgment refers to a task that is not given."
        )


def _check_coverage(tasks: Sequence[JudgeTask], judgments: Sequence[Judgment]) -> None:
    """Every task judged at least once, never twice in the same order."""
    seen = {(j.task_id, j.order) for j in judgments}
    if len(seen) != len(judgments):
        raise DomainError(
            "judgment_duplicate", "A task was judged twice in the same order."
        )
    if {t.task_id for t in tasks} - {task_id for task_id, _ in seen}:
        raise DomainError("judgments_incomplete", "A task has no judgment.")


def summarize(
    tasks: Sequence[JudgeTask],
    judgments: Sequence[Judgment],
    *,
    seed: int = DEFAULT_SEED,
    resamples: int = DEFAULT_RESAMPLES,
) -> JudgeSummary:
    if resamples < 1:
        raise DomainError("bad_resamples", "At least one resample is needed.")
    check_unique_ids(tasks)
    _check_known(tasks, judgments)
    if not judgments:
        raise DomainError("judge_no_valid", "The judge gave no valid reply.")
    invalid_rate = _check_invalid(judgments)
    _check_coverage(tasks, judgments)
    diffs = _diffs_by_task(judgments)
    per_task = [diffs[t.task_id] for t in tasks if t.task_id in diffs]
    if not per_task:
        raise DomainError("judge_no_valid", "The judge gave no valid reply.")
    deltas = np.array([sum(d.values()) / len(d) for d in per_task], dtype=np.float64)
    wins = (np.sign(deltas) + 1) / 2
    both = [d for d in per_task if len(d) == 2]
    agree = [_sign(d["original_first"]) == _sign(d["quantized_first"]) for d in both]

    picks = np.random.default_rng(seed).integers(
        0, len(deltas), size=(resamples, len(deltas))
    )
    winrate, score_delta = float(wins.mean()), float(deltas.mean())
    return JudgeSummary(
        tasks=len(deltas),
        winrate=winrate,
        winrate_ci=_interval(wins, picks, winrate),
        score_delta=score_delta,
        score_delta_ci=_interval(deltas, picks, score_delta),
        swap_agreement=sum(agree) / len(agree) if agree else None,
        invalid_rate=invalid_rate,
        length_ratio=_length_ratio(tasks),
    )
