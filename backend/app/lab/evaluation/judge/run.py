"""A judge run: every pair judged, each judgment logged as soon as it is made."""

from collections.abc import Sequence
from pathlib import Path

from app.lab.artifacts.hashing import ArtifactDigest
from app.lab.engines.contract import InferenceEngine
from app.lab.evaluation.judge.outputs import JudgmentLog
from app.lab.evaluation.judge.pairs import JudgeTask, Judgment, judge_pairs


def run_judge(
    engine: InferenceEngine, tasks: Sequence[JudgeTask], log_path: Path
) -> tuple[list[Judgment], ArtifactDigest]:
    """When the engine fails the lines so far stay in the log and the error goes on."""
    with JudgmentLog(log_path) as log:
        judgments = judge_pairs(engine, tasks, on_judgment=log.append)
        return judgments, log.close()
