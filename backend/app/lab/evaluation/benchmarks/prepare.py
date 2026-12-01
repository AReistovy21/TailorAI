"""Preparation job: download the datasets of the allowed benchmarks."""

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from lm_eval.tasks import get_task_dict  # type: ignore[import-untyped]  # lm-eval ships no type hints

from app.core.errors import DomainError
from app.lab.evaluation.benchmarks.hf_env import hf_datasets
from app.lab.evaluation.benchmarks.tasks import (
    benchmark_task_manager,
    check_tasks,
    leaf_tasks,
)


class ProgressJob(Protocol):
    """The part of `JobContext` the preparation uses."""

    def log(self, line: str) -> None: ...

    def is_cancelled(self) -> bool: ...


def _fetch_with_lm_eval(task_name: str) -> None:
    # building the task makes lm-eval load its dataset with the same arguments the
    # evaluation will use, so the offline run finds it in the cache
    get_task_dict([task_name], benchmark_task_manager())


def prepare_benchmark_data(
    tasks: list[str],
    data_dir: Path,
    job: ProgressJob,
    *,
    fetch: Callable[[str], None] = _fetch_with_lm_eval,
) -> None:
    """Download every dataset `tasks` needs into `<data_dir>/benchmarks`."""
    check_tasks(tasks)
    leaves = [leaf for name in tasks for leaf in leaf_tasks(name)]
    with hf_datasets(data_dir, offline=False):
        for done, leaf in enumerate(leaves):
            if job.is_cancelled():
                raise DomainError(
                    "benchmark_prepare_cancelled", "The preparation was cancelled."
                )
            job.log(f"Downloading {leaf} ({done + 1}/{len(leaves)})")
            fetch(leaf)
    job.log("Benchmark data ready.")
